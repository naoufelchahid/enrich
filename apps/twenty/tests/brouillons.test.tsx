// @vitest-environment happy-dom
import { createRequire } from "node:module";
import { act } from "react";
import { expect, it, vi } from "vitest";
import { Pilotage } from "../src/components/Brouillons";
import { crm } from "../src/components/campaign-client";
const { createRoot } = createRequire(import.meta.url)("react-dom/client");
it("la sélection et la sauvegarde ne lancent aucun dépôt", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const host = document.createElement("main");
  document.body.append(host);
  const root = createRoot(host);
  const post = vi.spyOn(crm, "post").mockResolvedValue({
    version: 0,
    actif: false,
    options: {
      choix: [],
      campagnes: [],
      jours: [1],
      plafond: 2,
      debut: "09:00",
      fin: "18:00",
      minutes: 10,
    },
    lignes: [
      { id: "a", origine: "c", campagne: "Lot", nom: "A" },
      {
        id: "b",
        origine: "c",
        campagne: "Lot",
        nom: "B",
        motif: "Exclusion",
        examen: {
          objet: "Version refusée",
          corps: "Dernière proposition",
          motifs: [["Revoir le ton"], ["CTA absent"], ["Accroche banale"]],
        },
      },
    ],
  });
  async function clic(texte: string) {
    const btn = [...host.querySelectorAll("button")].find((b) =>
      b.textContent?.includes(texte),
    )!;
    await act(async () => btn.click());
  }
  try {
    await act(async () => root.render(<Pilotage />));
    expect(host.textContent).toContain("Brouillons uniquement");
    expect(host.querySelector("table")).toBeNull();
    await clic("Choisir des valeurs");
    await act(async () =>
      host
        .querySelector<HTMLInputElement>(
          "#prospection_campaigns-options input",
        )!
        .click(),
    );
    expect(host.querySelectorAll("tbody tr")).toHaveLength(2);
    expect(host.textContent).toContain("Dernière proposition");
    expect(host.textContent).toContain("Accroche banale");
    await clic("Fermer");
    await clic("Tout sélectionner");
    await clic("Enregistrer sans lancer");
    expect(post).toHaveBeenLastCalledWith(
      "/s/prospection",
      expect.objectContaining({
        donnees: expect.objectContaining({
          mode: "sauver",
          options: expect.objectContaining({ choix: ["a"] }),
        }),
      }),
    );
    expect(host.querySelector("table")).toBeNull();
    await clic("Choisir des valeurs");
    await act(async () =>
      host
        .querySelector<HTMLInputElement>(
          "#prospection_campaigns-options input",
        )!
        .click(),
    );
    expect(host.querySelectorAll("tbody tr")).toHaveLength(2);
    await clic("Fermer");
    await clic("Tout sélectionner");
    const lancer = [...host.querySelectorAll("button")].find((b) =>
      b.textContent?.includes("Lancer la campagne"),
    )!;
    expect(lancer.disabled).toBe(true);
    const choisir = (nom: string) => act(async () => {
      host.querySelector<HTMLInputElement>(`input[value="${nom}"]`)!.click();
    });
    await choisir("transformation");
    await clic("Lancer la campagne");
    expect(host.textContent).toContain("brouillon(s) · Transformationnelle");
    await choisir("operationnelle");
    expect(host.textContent).not.toContain("Confirmer le dépôt");
    await clic("Lancer la campagne");
    expect(host.textContent).toContain("brouillon(s) · Opérationnelle");
    expect(post).toHaveBeenCalledTimes(2);
    for (const [status, message] of [
      [403, "Accès refusé"],
      [409, "Plan ou sélection en conflit"],
      [422, "Paramètres refusés"],
      [504, "Délai de réponse dépassé"],
    ] as const) {
      if (status !== 403) await clic("Lancer la campagne");
      post.mockRejectedValueOnce({ status, body: "détail privé" });
      await clic("Confirmer le dépôt de 1");
      const alerte = host.querySelector('[role="alert"]')?.textContent;
      expect(alerte).toContain(`Lancement (HTTP ${status})`);
      expect(alerte).toContain(message);
      expect(alerte).not.toContain("détail privé");
    }
    expect(host.textContent).not.toContain("Lancer la campagne");
    expect(host.textContent).toContain("État à vérifier");
    expect(post).toHaveBeenCalledTimes(6);
    expect(post).toHaveBeenLastCalledWith(
      "/s/prospection",
      expect.objectContaining({
        donnees: expect.objectContaining({
          mode: "demarrer",
          options: expect.objectContaining({ approche: "operationnelle" }),
        }),
      }),
    );
    await clic("Actualiser");
    expect(host.querySelector('[role="alert"]')).toBeNull();
    expect(host.textContent).toContain("À l’arrêt");
  } finally {
    await act(async () => root.unmount());
    host.remove();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
});
