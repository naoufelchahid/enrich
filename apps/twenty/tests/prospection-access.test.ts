import { expect, it, vi, afterEach } from "vitest";
import { RestApiClient } from "twenty-client-sdk/rest";
import { handler } from "../src/logic/prospection-access";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

function configurerAcces() {
  const claims = { workspaceId: "ws", userWorkspaceId: "operator" };
  vi.stubEnv(
    "TWENTY_APP_ACCESS_TOKEN",
    "h." + Buffer.from(JSON.stringify(claims)).toString("base64url") + ".s",
  );
  vi.stubEnv("ENRICH_WORKSPACE_ID", "ws");
  vi.stubEnv("ENRICH_ACCOUNT_ID", "operator");
  vi.stubEnv("ENRICH_SERVICE_SECRET", "test");
  vi.stubEnv("ENRICH_ADMISSION_URL", "https://example.org/v1/campaigns");
}

it("refuse une fiche étrangère avant le relais interne", async () => {
  configurerAcces();
  const id = crypto.randomUUID();
  const get = vi
    .spyOn(RestApiClient.prototype, "get")
    .mockResolvedValue({ data: { person: { id: "autre" } } });
  const relay = vi.fn().mockResolvedValue(Response.json({ ok: true }));
  vi.stubGlobal("fetch", relay);
  const call = () =>
    handler({
      userWorkspaceId: "operator",
      body: { route: "historique", personne: id },
    } as Parameters<typeof handler>[0]);
  await call();
  expect(relay).not.toHaveBeenCalled();
  get.mockResolvedValue({ data: { person: { id } } });
  await call();
  expect(relay).toHaveBeenCalledOnce();
});

it("conserve le statut des erreurs de brouillons sans exposer le contenu ni répéter la commande", async () => {
  configurerAcces();
  vi.spyOn(RestApiClient.prototype, "get").mockResolvedValue({
    data: { people: [] },
    pageInfo: { hasNextPage: false },
  });
  const relay = vi
    .fn()
    .mockResolvedValueOnce(new Response("privé", { status: 409 }))
    .mockRejectedValueOnce(
      Object.assign(new Error(), { name: "TimeoutError" }),
    );
  vi.stubGlobal("fetch", relay);
  const call = () =>
    handler({
      userWorkspaceId: "operator",
      body: { route: "brouillons", donnees: { mode: "demarrer" } },
    } as unknown as Parameters<typeof handler>[0]);
  expect(await call()).toMatchObject({ status: 409, body: {} });
  expect(await call()).toMatchObject({ status: 504, body: {} });
  expect(relay).toHaveBeenCalledTimes(2);
});
