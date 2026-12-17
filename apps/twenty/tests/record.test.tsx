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
vi.mock("../src/components/campaign-client", async (original) => ({
  ...(await original<typeof import("../src/components/campaign-client")>()),
  crm: { get: fixture.get, post: fixture.post },
  launch: fixture.launch,
  openRecord: fixture.openRecord,
  states: {
    queued: "En attente",
    succeeded: "Terminée",
    failed: "En échec",
    suspended: "Import suspendu",
  },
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
    "40 %",
    "50 %",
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

it("admet une seule reprise de la génération affichée après deux activations", async () => {
  fixture.get.mockResolvedValue({
    data: {
      sectorCampaign: {
        ...row,
        campaignState: "suspended",
        importRecovery: {
          generation: 2,
          remaining: 2,
          checks: 3,
          operation: "domain:company3.example.test",
        },
      },
    },
  });
  await render();
  expect(host.textContent).toContain("Vérifications effectuées 3/3");
  const button = Array.from(host.querySelectorAll("button")).find(
    (b) => b.textContent === "Reprendre l’import",
  )!;
  await act(async () => {
    button.click();
    button.click();
  });
  expect(
    fixture.post.mock.calls.filter(([path]) => path.endsWith("/reprendre")),
  ).toEqual([
    [
      "/s/recherche-par-secteur/reprendre",
      { campaign_id: row.id, generation: 2 },
    ],
  ]);
  expect(button.disabled).toBe(true);
  expect(host.textContent).toContain("Reprise de l’import admise.");
});

it.skipIf(!process.env.ENRICH_TEST_TWENTY_CAMPAIGN)(
  "SC-001 déclenche la fonction installée depuis la fiche suspendue",
  async () => {
    const { readFileSync, writeFileSync } = await import("node:fs");
    const live = JSON.parse(
      readFileSync(process.env.ENRICH_TEST_TWENTY_CONFIG!, "utf8"),
    );
    const id = process.env.ENRICH_TEST_TWENTY_CAMPAIGN!;
    const browser = window as unknown as {
      happyDOM: { setURL(url: string): void };
    };
    browser.happyDOM.setURL(live.base);
    fixture.id = id;
    async function call(path: string, body?: unknown) {
      const response = await fetch(live.base + path, {
        method: body === undefined ? "GET" : "POST",
        headers: {
          Authorization: "Bearer " + live.token,
          "Content-Type": "application/json",
        },
        ...(body === undefined ? {} : { body: JSON.stringify(body) }),
      });
      expect(response.ok).toBe(true);
      const result = await response.json();
      if (path.endsWith("/reprendre")) {
        expect(response.status).toBe(202);
        writeFileSync(
          process.env.ENRICH_TEST_TWENTY_RECEIPT!,
          JSON.stringify(result),
        );
      }
      return result;
    }
    fixture.get.mockImplementation(call);
    fixture.post.mockImplementation(call);
    await render();
    await vi.waitFor(
      () => expect(host.textContent).toContain("Reprendre l’import"),
      { timeout: 20000 },
    );
    const button = Array.from(host.querySelectorAll("button")).find(
      (b) => b.textContent === "Reprendre l’import",
    )!;
    await act(async () => {
      button.click();
      button.click();
    });
    await vi.waitFor(
      () => expect(host.textContent).toContain("Reprise de l’import admise."),
      { timeout: 30000 },
    );
    expect(
      fixture.post.mock.calls.filter(([path]) => path.endsWith("/reprendre")),
    ).toHaveLength(1);
    expect(button.disabled).toBe(true);
  },
  60000,
);

it("désigne la ligne refusée et le motif de Twenty après clôture", async () => {
  fixture.get.mockResolvedValue({
    data: {
      sectorCampaign: {
        ...row,
        campaignState: "partial",
        importRecovery: {
          generation: 1,
          checks: 0,
          remaining: 0,
          refusals: [
            {
              source_rank: 2,
              operation: "email:refused@test",
              reason: "Champ companyId invalide",
            },
          ],
        },
      },
    },
  });
  await render();
  expect(
    host.querySelector('[aria-label="Écritures refusées"]')?.textContent,
  ).toBe("Ligne 3 · email:refused@test · Champ companyId invalide");
});

it("calcule chaque part sur la population annoncée et expose les six verdicts", async () => {
  fixture.get.mockResolvedValue({
    data: {
      sectorCampaign: {
        ...row,
        campaignState: "running",
        counters: {
          rows: 50,
          submitted: 30,
          good_contacts: 12,
          created_people: 9,
          categories: {
            ok: 12,
            catch_all: 6,
            invalid: 3,
            unknown: 7,
            other: 2,
            unverified: 0,
          },
        },
      },
    },
  });
  await render();
  const cards = Array.from(host.querySelectorAll(".campaign-result-card"));
  const legend = (card: Element) =>
    Array.from(card.querySelectorAll("li"), (item) =>
      Array.from(item.querySelectorAll("span"), (span) => span.textContent),
    );
  expect(legend(cards[0])).toEqual([
    ["Valides", "12", "24 %"],
    ["Avec e-mail non validé", "18", "36 %"],
    ["Sans e-mail", "20", "40 %"],
  ]);
  expect(legend(cards[1])).toEqual([
    ["Créations confirmées", "9", "18 %"],
    ["Sans nouvelle fiche", "41", "82 %"],
  ]);
  expect(legend(cards[2])).toEqual([
    ["Valides", "12", "40 %"],
    ["Catch-all", "6", "20 %"],
    ["Invalides", "3", "10 %"],
    ["Inconnus", "7", "23,3 %"],
    ["Autres", "2", "6,7 %"],
    ["Non vérifiés", "0", "0 %"],
  ]);
  expect(host.textContent).toContain("Bilan provisoire");
  expect(host.querySelectorAll(".campaign-ring")).toHaveLength(3);
  expect(host.textContent).not.toMatch(
    /Chronologie|Couverture des données reçues/,
  );
});

it("distingue une population nulle d’une mesure encore inconnue", async () => {
  fixture.get.mockResolvedValue({
    data: {
      sectorCampaign: {
        ...row,
        campaignState: "succeeded",
        counters: { rows: 0, submitted: 0 },
      },
    },
  });
  await render();
  expect(host.textContent).toContain("Non calculable — aucun contact reçu");
  expect(host.textContent).toContain(
    "Non calculable — aucun contact avec e-mail",
  );
  expect(host.querySelector(".campaign-ring")).toBeNull();
  expect(host.textContent).toContain("Bilan clos");
  fixture.get.mockResolvedValue({
    data: { sectorCampaign: { ...row, counters: { rows: 5 } } },
  });
  await reopen();
  expect(host.textContent).toContain("En attente de données");
  expect(host.textContent).not.toContain("0 %");
});

it("verrouille le rejeu d’admission et explique la demande en cours", async () => {
  let resolve!: (value: { state: string }) => void;
  fixture.launch.mockReturnValue(
    new Promise((r) => {
      resolve = r;
    }),
  );
  await render();
  const retry = Array.from(host.querySelectorAll("button")).find(
    (button) => button.textContent === "Réessayer le lancement",
  )!;
  await act(async () => {
    retry.click();
    retry.click();
  });
  expect(fixture.launch).toHaveBeenCalledTimes(1);
  expect(host.textContent).toContain("Confirmation du lancement en cours");
  expect(host.textContent).not.toContain("Reprendre l’import");
  await act(async () => resolve({ state: "queued" }));
  expect(host.textContent).toContain("En attente");
});

it.each(
  [360, 960].flatMap((width) => [0, 50].map((rows) => ({ width, rows }))),
)("panneau de $width px avec $rows contacts reçus", async ({ width, rows }) => {
  host.style.width = width + "px";
  fixture.get.mockResolvedValue({
    data: {
      sectorCampaign: {
        ...row,
        campaignState: "succeeded",
        counters: {
          rows,
          submitted: rows ? 30 : 0,
          good_contacts: rows ? 12 : 0,
          created_people: rows ? 9 : 0,
        },
      },
    },
  });
  await act(async () =>
    root.render(<CampaignRecord panel initialView="bilan" />),
  );
  expect(host.querySelectorAll(".campaign-result-card")).toHaveLength(3);
  expect(host.textContent).toContain(rows ? "24 %" : "aucun contact reçu");
  expect(host.textContent).not.toMatch(
    /Réessayer le lancement|Reprendre l’import/,
  );
});
