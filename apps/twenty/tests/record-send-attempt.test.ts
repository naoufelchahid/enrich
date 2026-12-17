import { afterEach, expect, it, vi } from "vitest";
import { RestApiClient } from "twenty-client-sdk/rest";
import { handler } from "../src/logic/recordSendAttempt";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
});
it("déduplique et ordonne les essais de chaque personne et conserve la désinscription", async () => {
  const token =
    "header." +
    Buffer.from(
      JSON.stringify({ workspaceId: "ws", userWorkspaceId: "operator" }),
    ).toString("base64url") +
    ".sig";
  vi.stubEnv("TWENTY_APP_ACCESS_TOKEN", token);
  vi.stubEnv("ENRICH_WORKSPACE_ID", "ws");
  vi.stubEnv("ENRICH_ACCOUNT_ID", "operator");
  const [a, b] = [crypto.randomUUID(), crypto.randomUUID()];
  const blank = {
    sectorAttempts: [],
    sectorAttemptVersion: 0,
    sectorSendStatus: "PENDING",
    sectorLastSuccess: null,
    prospectingUnsubscribed: true,
  };
  const records = new Map([
    [a, { ...blank, id: a }],
    [b, { ...blank, id: b }],
  ]);
  vi.spyOn(RestApiClient.prototype, "get").mockImplementation(async (path) => ({
    data: {
      person: structuredClone(records.get(path.split("/").at(-1) as typeof a)),
    },
  }));
  vi.spyOn(RestApiClient.prototype, "patch").mockImplementation(
    async (_path, body, options) => {
      const [, id, version] = String(options?.query?.filter).match(
        /id\[eq\]:(.+),sectorAttemptVersion\[eq\]:(\d+)/,
      )!;
      const record = records.get(id as typeof a)!;
      if (record.sectorAttemptVersion !== Number(version))
        return { data: { updatePeople: [] } };
      Object.assign(record, body);
      return { data: { updatePeople: [{ id }] } };
    },
  );
  const submit = (
    person: string,
    result: string,
    date: string,
    id = crypto.randomUUID(),
  ) =>
    handler({
      userWorkspaceId: "operator",
      body: { person, attempt: { id, result, date } },
    } as Parameters<typeof handler>[0]);
  const date = "2025-01-02T08:00:00.000Z",
    duplicate = crypto.randomUUID();
  await Promise.all([
    submit(a, "SENT", date, duplicate),
    submit(a, "SENT", date, duplicate),
  ]);
  expect(records.get(a)?.sectorSendStatus).toBe("SENT");
  expect(records.get(b)).toMatchObject(blank);
  await submit(a, "FAILED", "2025-01-03T08:00:00Z");
  await submit(a, "SENT", "2025-01-01T08:00:00Z");
  await submit(b, "FAILED", date);
  expect(records.get(a)).toMatchObject({
    sectorAttemptVersion: 3,
    sectorSendStatus: "FAILED",
    sectorLastSuccess: date,
    prospectingUnsubscribed: true,
  });
  expect(records.get(b)).toMatchObject({
    sectorAttemptVersion: 1,
    sectorSendStatus: "FAILED",
    sectorLastSuccess: null,
    prospectingUnsubscribed: true,
  });
});
