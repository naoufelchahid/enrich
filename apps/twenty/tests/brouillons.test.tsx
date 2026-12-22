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
      {
        id: "a",
        origine: "c",
        campagne: "Lot",
        nom: "A",
        entreprise: "e",
        societe: "Exemple",
        segment: "petite",
        effectif: 32,
      },
      {
        id: "b",
        origine: "c",
        campagne: "Lot",
        nom: "B",
        motif: "Exclusion",
        decision: {
          pattern: "P1",
          axe: "formation",
          justification: "Formation demandée",
        },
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
    await clic("Choisir les campagnes");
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
    expect(host.textContent).toContain("P1 · formation");
    expect(host.textContent).toContain("Formation demandée");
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
    await clic("Choisir les campagnes");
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
      b.textContent?.includes("Préparer les brouillons"),
    )!;
    expect(lancer.disabled).toBe(false);
    const select = host.querySelector<HTMLSelectElement>(".draft-segment")!;
    expect(select.textContent).toContain("Auto · Petite");
    await clic("Préparer les brouillons");
    expect(host.textContent).toContain("Confirmer le dépôt de 1 brouillon");
    await act(async () => {
      select.value = "grande";
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    expect(host.textContent).not.toContain("Confirmer le dépôt");
    await clic("Préparer les brouillons");
    expect(post).toHaveBeenCalledTimes(2);
    for (const [status, message] of [
      [403, "Accès refusé"],
      [409, "Plan ou sélection en conflit"],
      [422, "Paramètres refusés"],
      [504, "Délai de réponse dépassé"],
    ] as const) {
      if (status !== 403) await clic("Préparer les brouillons");
      post.mockRejectedValueOnce({ status, body: "détail privé" });
      await clic("Confirmer le dépôt de 1");
      const alerte = host.querySelector('[role="alert"]')?.textContent;
      expect(alerte).toContain(`Lancement (HTTP ${status})`);
      expect(alerte).toContain(message);
      expect(alerte).not.toContain("détail privé");
    }
    expect(host.textContent).not.toContain("Préparer les brouillons");
    expect(host.textContent).toContain("État à vérifier");
    expect(post).toHaveBeenCalledTimes(6);
    expect(post).toHaveBeenLastCalledWith(
      "/s/prospection",
      expect.objectContaining({
        donnees: expect.objectContaining({
          mode: "demarrer",
          options: expect.objectContaining({
            approche: "segmentation",
            segments: { e: "grande" },
          }),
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

it("limite les compteurs au lot et protège les choix pendant la préparation", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const host = document.createElement("main");
  document.body.append(host);
  const root = createRoot(host);
  const post = vi.spyOn(crm, "post").mockResolvedValue({
    version: 1,
    actif: false,
    verrou: false,
    options: {
      choix: [],
      campagnes: ["c"],
      approche: "transformation",
      jours: [1],
      debut: "09:00",
      fin: "18:00",
      minutes: 10,
      plafond: 8,
    },
    lignes: [
      {
        id: "a",
        origine: "c",
        campagne: "Lot",
        nom: "Élodie",
        poste: "Direction",
      },
      { id: "b", origine: "c", campagne: "Lot", nom: "Noé", societe: "Essai" },
      {
        id: "c",
        origine: "c",
        campagne: "Lot",
        nom: "Zoé",
        motif: "Adresse réservée",
      },
      {
        id: "d",
        origine: "c",
        campagne: "Lot",
        nom: "Luc",
        motif: "Déposé",
        date: "hier",
        ecart: 615,
      },
      { id: "e", origine: "x", campagne: "Autre", nom: "Max", date: "hier" },
    ],
  });
  const bouton = (texte: string) =>
    [...host.querySelectorAll("button")].find((b) =>
      b.textContent?.includes(texte),
    )!;
  const clic = (texte: string) =>
    act(async () => {
      bouton(texte).click();
    });
  const saisie = (valeur: string) =>
    act(async () => {
      const champ = host.querySelector<HTMLInputElement>(
        'input[type="search"]',
      )!;
      Object.getOwnPropertyDescriptor(
        HTMLInputElement.prototype,
        "value",
      )!.set!.call(champ, valeur);
      champ.dispatchEvent(new Event("input", { bubbles: true }));
    });
  try {
    await act(async () => root.render(<Pilotage />));
    expect(host.textContent).toContain("Shadow IA");
    expect(bouton("Déposés").textContent).toContain("1");
    expect(bouton("Disponibles").textContent).toContain("2");
    expect(bouton("Exclus").textContent).toContain("1");
    expect(host.querySelector("tbody")!.textContent).toContain(
      "Adresse réservée",
    );
    expect(host.textContent).toContain("10 min 15 s");
    expect(bouton("Préparer les brouillons").disabled).toBe(true);
    await clic("Disponibles");
    expect(bouton("Disponibles").classList.contains("draft-current")).toBe(
      true,
    );
    expect(bouton("Tous").getAttribute("aria-pressed")).toBe("false");
    expect(host.querySelectorAll("tbody tr")).toHaveLength(2);
    await saisie("elodie");
    expect(host.querySelectorAll("tbody tr")).toHaveLength(1);
    await clic("Sélectionner les résultats");
    await saisie("essai");
    await clic("Sélectionner les résultats");
    expect(bouton("Sélectionnés").textContent).toContain("2");
    expect(host.textContent).toContain("Modifications non enregistrées");
    await clic("Actualiser");
    await clic("Conserver mes choix");
    expect(post).toHaveBeenCalledTimes(1);
    await act(async () => {
      host
        .querySelector<HTMLButtonElement>('[aria-label="Retirer Lot"]')!
        .click();
    });
    expect(host.textContent).toContain("décochera 2 contacts");
    await clic("Conserver la campagne");
    expect(bouton("Préparer les brouillons").disabled).toBe(false);
    expect(host.querySelector("#draft-schedule")).toBeNull();
    await clic("Modifier");
    await act(async () => {
      host.querySelector<HTMLInputElement>(".draft-days input")!.click();
    });
    expect(bouton("Préparer les brouillons").disabled).toBe(true);
    expect(bouton("Enregistrer sans lancer").disabled).toBe(true);
    await clic("Actualiser");
    await clic("Abandonner et actualiser");
    expect(post).toHaveBeenCalledTimes(2);
    expect(host.textContent).not.toContain("Modifications non enregistrées");
    expect(bouton("Sélectionnés").textContent).toContain("0");
  } finally {
    await act(async () => root.unmount());
    host.remove();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
});

it("affiche la sélection active, le suivi et les motifs sans déclencher le traitement", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const host = document.createElement("main");
  const root = createRoot(host);
  const etat = {
    version: 1,
    actif: true,
    verrou: false,
    depotsJour: 7,
    etape: "Relecture",
    variantes: {
      etat: "active",
      total: 35,
      petite: 11,
      moyenne: 12,
      grande: 12,
    },
    options: {
      approche: "segmentation",
      choix: ["a"],
      campagnes: ["c"],
      jours: [1],
      plafond: 8,
      debut: "09:00",
      fin: "18:00",
      minutes: 5,
    },
    lignes: [
      { id: "a", nom: "Alice", origine: "c", campagne: "Lot", motif: "" },
      {
        id: "b",
        nom: "B",
        origine: "c",
        campagne: "Lot",
        motif: "Examen humain · Profil inaccessible",
      },
      {
        id: "c",
        nom: "C",
        origine: "c",
        campagne: "Lot",
        motif: "Contact antérieur",
      },
      {
        id: "d",
        nom: "D",
        origine: "c",
        campagne: "Lot",
        motif: "Déposé",
        date: "21/12",
        decision: {
          axe: "formation",
          pattern: "P1",
          combinaison: "P1-A-B",
          accroche: "A",
          offre: "B",
        },
      },
    ],
  };
  const post = vi.spyOn(crm, "post").mockResolvedValue(etat);
  try {
    await act(async () => root.render(<Pilotage />));
    for (const texte of [
      "35 variantes actives",
      "le modèle choisit l’axe selon la fonction",
      "11 variantes",
      "7 / 8 dépôts",
      "Relecture · Alice",
      "P1-A-B",
      "À vérifier 1",
      "Exclus 1",
      "Déposés 1",
    ])
      expect(host.textContent).toContain(texte);
    const filtre = [...host.querySelectorAll("button")].find((b) =>
      b.textContent?.includes("À vérifier"),
    )!;
    await act(async () => filtre.click());
    expect(host.querySelectorAll("tbody tr")).toHaveLength(1);
    expect(host.querySelector("tbody")?.textContent).toContain(
      "Profil inaccessible",
    );
    expect(post).toHaveBeenLastCalledWith("/s/prospection", {
      route: "brouillons",
      donnees: { mode: "lire" },
    });
  } finally {
    await act(async () => root.unmount());
    post.mockRestore();
    vi.unstubAllGlobals();
  }
});

it.each([true, false])(
  "confirme une reprise ciblée sans relancer le plan, avec texte %s",
  async (texte) => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    const host = document.createElement("main");
    const root = createRoot(host);
    const etat = {
      version: 5,
      actif: false,
      verrou: false,
      options: {
        approche: "segmentation",
        choix: [],
        campagnes: ["c"],
        jours: [1],
        plafond: 8,
        debut: "09:00",
        fin: "18:00",
        minutes: 5,
      },
      lignes: [
        {
          id: "a",
          nom: "Alice",
          origine: "c",
          campagne: "Lot",
          motif: "Examen humain · Vérifier",
          reprogrammable: true,
          examen: texte
            ? {
                motifs: [["Ton"], ["Format"]],
                versions: [
                  {
                    objet: "Une question",
                    corps: "Lettre A",
                    decision: { combinaison: "P1-A-A" },
                    erreurs: [],
                  },
                  {
                    objet: "Autre question",
                    corps: "Lettre B",
                    decision: { combinaison: "P2-A-A" },
                    erreurs: ["Format"],
                  },
                ],
              }
            : undefined,
        },
      ],
    };
    const post = vi.spyOn(crm, "post").mockResolvedValue(etat);
    async function clic(t: string) {
      const b = [...host.querySelectorAll("button")].find((n) =>
        n.textContent?.includes(t),
      )!;
      expect(b.disabled).toBe(false);
      await act(async () => b.click());
    }
    try {
      await act(async () => root.render(<Pilotage />));
      await clic("Examiner");
      expect(host.textContent).not.toContain("Approuver la version 2");
      await clic(
        texte ? "Approuver la version 1" : "Reprogrammer les contrôles",
      );
      expect(post).toHaveBeenCalledTimes(1);
      await clic("Confirmer pour Alice");
      expect(post).toHaveBeenLastCalledWith("/s/prospection", {
        route: "brouillons",
        donnees: {
          mode: texte ? "valider" : "reprogrammer",
          version: 5,
          cible: "a",
          ...(texte ? { numero: 1 } : {}),
        },
      });
      expect(host.textContent).toContain("Le dépôt reste arrêté");
    } finally {
      await act(async () => root.unmount());
      post.mockRestore();
      vi.unstubAllGlobals();
    }
  },
);
