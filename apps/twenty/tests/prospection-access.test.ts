import { expect, it, vi, afterEach } from "vitest";
import { RestApiClient } from "twenty-client-sdk/rest";
import { handler } from "../src/logic/prospection-access";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("refuse une fiche étrangère avant le relais interne", async () => {
  const claims = { workspaceId: "ws", userWorkspaceId: "operator" };
  vi.stubEnv(
    "TWENTY_APP_ACCESS_TOKEN",
    "h." + Buffer.from(JSON.stringify(claims)).toString("base64url") + ".s",
  );
  vi.stubEnv("ENRICH_WORKSPACE_ID", "ws");
  vi.stubEnv("ENRICH_ACCOUNT_ID", "operator");
  vi.stubEnv("ENRICH_SERVICE_SECRET", "test");
  vi.stubEnv("ENRICH_ADMISSION_URL", "https://example.org/v1/campaigns");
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
