import { describe, expect, it, vi } from "vitest";
import { handleLaunch } from "../src/logic/launchCampaign";

vi.mock("twenty-sdk/front-component", () => ({}));

const id = "6cd59fcc-9472-4e46-bc0e-f211042fbac3";
const body = {
  campaign_id: id,
  criteria: { company_industry: ["construction"] },
};

function setup() {
  const records = new Map<string, any>();
  const crm = {
    async get(key: string) {
      return records.get(key) ?? null;
    },
    async create(record: any) {
      if (records.has(record.id)) throw new Error("duplicate");
      records.set(record.id, record);
    },
  };
  const admit = vi.fn(
    async (_body: unknown) =>
      new Response(JSON.stringify({ state: "queued" }), { status: 202 }),
  );
  return { records, crm, admit };
}

describe("admission depuis une fonction membre", () => {
  it("réutilise la même fiche lors de deux créations concurrentes", async () => {
    const { crm, admit, records } = setup();
    const request = () => handleLaunch(body, "ws", "member", crm, admit);
    const [a, b] = await Promise.all([request(), request()]);
    expect([a.body.campaign_id, b.body.campaign_id]).toEqual([id, id]);
    expect(records.size).toBe(1);
    expect(admit).toHaveBeenCalledTimes(2);
    const conflict = await handleLaunch(
      { ...body, criteria: { fetch_count: 5 } },
      "ws",
      "member",
      crm,
      admit,
    );
    expect(conflict.status).toBe(409);
    expect(admit).toHaveBeenCalledTimes(2);
  });
  it.each(["never_sent", "lost", "proxy_503", "refused"])(
    "conserve la fiche pour %s",
    async (scenario) => {
      const { records, crm, admit } = setup();
      if (scenario === "proxy_503")
        admit.mockResolvedValueOnce(new Response("{}", { status: 503 }));
      else if (scenario === "refused")
        admit.mockResolvedValueOnce(
          new Response('{"code":"admission_refused"}', { status: 503 }),
        );
      else admit.mockRejectedValueOnce(new Error(scenario));
      const a = await handleLaunch(body, "ws", "member", crm, admit);
      expect(a.body.campaign_id).toBe(id);
      expect(a.body.code).toBe(
        scenario === "refused" ? "admission_refused" : "admission_unknown",
      );
      const b = await handleLaunch(body, "ws", "member", crm, admit);
      expect(b.body.state).toBe("queued");
      expect(records.size).toBe(1);
    },
  );
});

it("refuse un membre ou un espace étranger avant la création", async () => {
  const { handler } = await import("../src/logic/launchCampaign");
  const settings = {
    ENRICH_WORKSPACE_ID: "ws",
    ENRICH_ACCOUNT_ID: "member",
    ENRICH_SERVICE_SECRET: "fixture",
    ENRICH_ADMISSION_URL: "http://unused.invalid",
    TWENTY_APP_ACCESS_TOKEN:
      "fixture." +
      Buffer.from(
        JSON.stringify({ workspaceId: "wrong", userWorkspaceId: "member" }),
      ).toString("base64url") +
      ".fixture",
  };
  for (const [key, value] of Object.entries(settings)) vi.stubEnv(key, value);
  try {
    for (const member of ["member", "other"]) {
      const result = await handler({
        body,
        userWorkspaceId: member,
      } as Parameters<typeof handler>[0]);
      expect(result.status).toBe(403);
    }
  } finally {
    vi.unstubAllEnvs();
  }
});

it("refuse une reprise étrangère ou une campagne inaccessible avant admission", async () => {
  const { handler } = await import("../src/logic/resumeImport");
  const { RestApiClient, RestApiClientError } =
    await import("twenty-client-sdk/rest");
  for (const [key, value] of Object.entries({
    ENRICH_WORKSPACE_ID: "ws",
    ENRICH_ACCOUNT_ID: "member",
    ENRICH_SERVICE_SECRET: "fixture",
    ENRICH_ADMISSION_URL: "http://unused.invalid",
    TWENTY_APP_ACCESS_TOKEN:
      "fixture." +
      Buffer.from(
        JSON.stringify({
          workspaceId: "ws",
          userWorkspaceId: "member",
        }),
      ).toString("base64url") +
      ".fixture",
  }))
    vi.stubEnv(key, value);
  const read = vi.spyOn(RestApiClient.prototype, "get");
  const admit = vi.spyOn(globalThis, "fetch");
  const request = (member: string) =>
    handler({
      body: { campaign_id: id, generation: 1 },
      userWorkspaceId: member,
    } as Parameters<typeof handler>[0]);
  try {
    expect((await request("other")).status).toBe(403);
    expect(read).not.toHaveBeenCalled();
    read.mockResolvedValueOnce({
      data: { sectorCampaign: { authorizedAccount: "other" } },
    });
    expect((await request("member")).status).toBe(403);
    for (const status of [403, 404]) {
      read.mockRejectedValueOnce(
        Object.assign(Object.create(RestApiClientError.prototype), { status }),
      );
      expect((await request("member")).status).toBe(status);
    }
    expect(admit).not.toHaveBeenCalled();
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
  }
});

it("verrouille avant l’UUID et conserve la demande après une réponse perdue", async () => {
  const { createSubmission } =
    await import("../src/components/campaign-client");
  let resolve!: (id: string) => void;
  const prepare = vi.fn(
    () =>
      new Promise<string>((done) => {
        resolve = done;
      }),
  );
  const send = vi
    .fn()
    .mockRejectedValueOnce(new Error("réponse perdue"))
    .mockResolvedValueOnce({ campaign_id: id, code: "admission_refused" });
  const submit = createSubmission(prepare, send);
  const first = submit(body.criteria);
  const second = submit({ fetch_count: 5 });
  expect(prepare).toHaveBeenCalledTimes(1);
  resolve(id);
  await expect(first).rejects.toThrow();
  await expect(second).rejects.toThrow();
  const refused = await submit({ fetch_count: 5 });
  expect(refused.code).toBe("admission_refused");
  expect(await submit({})).toBe(refused);
  expect(send.mock.calls).toEqual([
    [id, body.criteria, true],
    [id, body.criteria, true],
  ]);
});
