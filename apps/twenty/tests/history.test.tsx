// @vitest-environment happy-dom
import { createRequire } from "node:module";
import { act, type ComponentType } from "react";
import { expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ get: vi.fn(), open: vi.fn() }));
vi.mock("twenty-sdk/define", () => ({
  defineFrontComponent: ({ component }: { component: ComponentType }) =>
    component,
}));
vi.mock("twenty-sdk/front-component", () => ({
  useRecordId: () => null,
  useFrontComponentId: () => "history",
  SidePanelPages: { ViewFrontComponent: "detail" },
  openSidePanelPage: api.open,
}));
vi.mock("../src/components/campaign-client", () => ({
  crm: { get: api.get },
  states: { queued: "En attente", succeeded: "Terminée" },
  waitingReason: () => "Vérification des écritures après interruption",
}));
import definition from "../src/components/CampaignList";
const History = definition as unknown as ComponentType;
const { createRoot } = createRequire(import.meta.url)("react-dom/client");

it("relit les pages autorisées, distingue les homonymes et ouvre le bon bilan", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const host = document.createElement("main");
  const root = createRoot(host);
  api.get.mockImplementation(
    async (_path, { query }: { query: { starting_after?: string } }) => {
      const next = !!query.starting_after;
      return {
        data: {
          sectorCampaigns: [
            {
              id: next ? "older" : "recent",
              name: "Recherche",
              createdAt: next ? "2026-11-01" : "2026-12-01",
              campaignState: next ? "succeeded" : "queued",
              failureReason: next ? null : "interrupted",
            },
          ],
        },
        pageInfo: { hasNextPage: !next, endCursor: next ? null : "next" },
      };
    },
  );
  try {
    await act(async () => root.render(<History />));
    expect(host.querySelectorAll("tbody tr")).toHaveLength(2);
    expect(host.querySelector("tbody tr")?.textContent).toContain(
      "Vérification des écritures",
    );
    await act(async () =>
      host
        .querySelectorAll("tbody tr button")[1]
        .dispatchEvent(new MouseEvent("click", { bubbles: true })),
    );
    expect(api.open).toHaveBeenCalledWith(
      expect.objectContaining({
        recordId: "older",
        objectNameSingular: "sectorCampaign",
      }),
    );
    api.get.mockResolvedValue({
      data: { sectorCampaigns: [] },
      pageInfo: { hasNextPage: false },
    });
    await act(async () =>
      Array.from(host.querySelectorAll("button"))
        .find((b) => b.textContent === "Actualiser")!
        .click(),
    );
    expect(host.textContent).toContain("Aucune campagne");
    expect(host.textContent).toContain("Nouvelle campagne");
  } finally {
    await act(async () => root.unmount());
    vi.unstubAllGlobals();
  }
});
