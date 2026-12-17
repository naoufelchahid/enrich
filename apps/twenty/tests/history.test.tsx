// @vitest-environment happy-dom
import { createRequire } from "node:module";
import { act, type ComponentType } from "react";
import { expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  get: vi.fn(),
  open: vi.fn(),
  close: vi.fn(),
  post: vi.fn(),
  id: null as string | null,
}));
vi.mock("twenty-sdk/define", () => ({
  defineFrontComponent: ({ component }: { component: ComponentType }) =>
    component,
}));
vi.mock("twenty-sdk/front-component", () => ({
  useRecordId: () => api.id,
  closeSidePanel: api.close,
  useFrontComponentId: () => "history",
  SidePanelPages: { ViewFrontComponent: "detail" },
  openSidePanelPage: api.open,
}));
vi.mock("../src/components/campaign-client", async (original) => ({
  ...(await original<typeof import("../src/components/campaign-client")>()),
  crm: { get: api.get, post: api.post },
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

it("conserve la ligne d’origine lors du passage entre fiche, bilan et historique", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const host = document.body.appendChild(document.createElement("main"));
  const panel = document.body.appendChild(document.createElement("aside"));
  const listRoot = createRoot(host);
  let panelRoot = createRoot(panel);
  const rows = ["Alpha", "Bêta"].map((name, index) => ({
    id: String(index),
    name,
    criteria: { fetch_count: 5 },
    createdAt: "2026-12-01",
    campaignState: "succeeded",
    counters: index
      ? { rows: 50, submitted: 30, good_contacts: 12 }
      : { rows: 0, submitted: 0 },
  }));
  api.get.mockImplementation(async (path: string) =>
    path === "/rest/sectorCampaigns"
      ? { data: { sectorCampaigns: rows }, pageInfo: { hasNextPage: false } }
      : {
          data: { sectorCampaign: rows.find((r) => path.endsWith("/" + r.id)) },
        },
  );
  api.post.mockResolvedValue({});
  const button = (parent: HTMLElement, label: string) =>
    Array.from(parent.querySelectorAll("button")).find(
      (b) => b.textContent === label,
    )!;
  try {
    await act(async () => listRoot.render(<History />));
    for (const row of rows) {
      const origin = button(host, row.name);
      origin.focus();
      await act(async () => origin.click());
      expect(api.open).toHaveBeenLastCalledWith(
        expect.objectContaining({ recordId: row.id }),
      );
      api.id = row.id;
      await act(async () => panelRoot.render(<History />));
      expect(document.activeElement).toBe(panel.querySelector("h1"));
      expect(panel.querySelector("h1")?.textContent).toContain(row.name);
      expect(
        panel.querySelector('[aria-current="page"]')?.textContent,
      ).toContain("Fiche");
      await act(async () => button(panel, "Bilan").click());
      expect(
        panel.querySelector('[aria-current="page"]')?.textContent,
      ).toContain("Bilan");
      expect(document.activeElement).toBe(panel.querySelector("h1"));
      expect(panel.textContent).not.toContain("Critères de recherche");
      expect(panel.textContent).toContain(
        row.id === "0" ? "aucun contact reçu" : "24 %",
      );
      api.id = null;
      await act(async () => button(panel, "Campagnes sectorielles").click());
      expect(api.close).toHaveBeenCalled();
      expect(origin.id).toBe("sector-campaign-" + row.id);
      expect(origin.getAttribute("data-twenty-panel-origin")).toBe("true");
      await act(async () => panelRoot.unmount());
      panelRoot = createRoot(panel);
    }
    expect(host.querySelectorAll("tbody tr")).toHaveLength(2);
    expect(button(host, "Nouvelle campagne")).toBeTruthy();
    expect(button(host, "Actualiser")).toBeTruthy();
  } finally {
    api.id = null;
    await act(async () => {
      listRoot.unmount();
      panelRoot.unmount();
    });
    host.remove();
    panel.remove();
    vi.unstubAllGlobals();
  }
});
