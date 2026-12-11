// @vitest-environment happy-dom
import { createRequire } from "node:module";
import { act, type ReactNode } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

const fixture = vi.hoisted(() => ({
  openRecord: vi.fn(),
  get: vi.fn(),
  post: vi.fn(),
  launch: vi.fn(),
  id: "6cd59fcc-9472-4e46-bc0e-f211042fbac3",
}));
vi.mock("twenty-sdk/front-component", () => ({
  useRecordId: () => fixture.id,
}));
vi.mock("../src/components/campaign-client", () => ({
  crm: { get: fixture.get, post: fixture.post },
  launch: fixture.launch,
  openRecord: fixture.openRecord,
  states: { queued: "En attente", succeeded: "Terminée", failed: "En échec" },
  waitingReason: (s: string) => s,
}));
import { CampaignRecord } from "../src/components/CampaignDetailView";

const {
  createRoot,
}: {
  createRoot: (host: HTMLElement) => {
    render: (node: ReactNode) => void;
    unmount: () => void;
  };
} = createRequire(import.meta.url)("react-dom/client");
let host: HTMLElement;
let root: ReturnType<typeof createRoot>;
const row = {
  id: fixture.id,
  name: "Recette",
  criteria: { fetch_count: 100 },
  campaignState: "pending",
  failureReason: null as string | null,
};
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  Object.assign(row, { campaignState: "pending", failureReason: null });
  fixture.get
    .mockReset()
    .mockImplementation(async () => ({ data: { sectorCampaign: { ...row } } }));
  fixture.post.mockReset().mockResolvedValue({});
  fixture.launch.mockReset();
  host = document.createElement("main");
  document.body.append(host);
  root = createRoot(host);
});
async function render() {
  await act(async () => root.render(<CampaignRecord />));
}
async function reopen() {
  await act(async () => root.unmount());
  root = createRoot(host);
  await render();
}
afterEach(async () => {
  await act(async () => root.unmount());
  host.remove();
  vi.unstubAllGlobals();
});
it("consomme le refus immédiat puis suit la projection après réouverture", async () => {
  fixture.post.mockResolvedValueOnce({ code: "admission_refused" });
  await render();
  expect(host.textContent).toContain("Échec au lancement");
  await reopen();
  expect(host.textContent).toContain("Admission à confirmer");
  expect(host.textContent).toContain("Réessayer");
  Object.assign(row, { campaignState: "failed", failureReason: "launch" });
  await reopen();
  expect(host.textContent).toContain("Échec au lancement");
  expect(host.textContent).not.toContain("Réessayer le lancement");
});
it("préserve une admission déjà projetée malgré un refus antérieur", async () => {
  row.campaignState = "queued";
  fixture.post.mockResolvedValueOnce({ code: "admission_refused" });
  await render();
  expect(host.textContent).toContain("En attente");
  expect(host.textContent).not.toContain("Échec au lancement");
});
it("rejoue sur le même UUID avec les critères conservés", async () => {
  fixture.launch.mockResolvedValue({ state: "queued" });
  await render();
  await act(async () => host.querySelector("button")!.click());
  expect(fixture.launch).toHaveBeenCalledWith(row.id, row.criteria);
  expect(host.textContent).toContain("En attente");
});
it("retrouve le bilan et les créations après purge et réouverture", async () => {
  fixture.get.mockResolvedValue({
    data: {
      sectorCampaign: {
        ...row,
        campaignState: "succeeded",
        archivedAt: "2026-10-01T10:00:00Z",
        retentionState: "Purgée",
        counters: {
          rows: 10,
          submitted: 8,
          good_contacts: 4,
          good_with_linkedin: 3,
          created_people: 0,
          created_with_linkedin: 0,
        },
        createdPeople: [fixture.id],
      },
    },
  });
  await render();
  await reopen();
  for (const metric of [
    "4/10 (40 %)",
    "4/8 (50 %)",
    "3/4 (75 %)",
    "0/0 (Non calculable)",
    "Purgée",
  ])
    expect(host.textContent).toContain(metric);
  const contact = host.querySelector<HTMLButtonElement>(
    '[aria-label*="' + fixture.id + '"]',
  );
  expect(contact).toBeTruthy();
  await act(async () => contact!.click());
  expect(fixture.openRecord).toHaveBeenCalledWith(fixture.id, "person");
});
