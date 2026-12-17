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
      { id: "b", origine: "c", campagne: "Lot", nom: "B", motif: "Exclusion" },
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
    await clic("Lancer la campagne");
    expect(post).toHaveBeenCalledTimes(2);
    await clic("Confirmer le dépôt de 1");
    expect(post).toHaveBeenLastCalledWith(
      "/s/prospection",
      expect.objectContaining({
        donnees: expect.objectContaining({ mode: "demarrer" }),
      }),
    );
  } finally {
    await act(async () => root.unmount());
    host.remove();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
});
