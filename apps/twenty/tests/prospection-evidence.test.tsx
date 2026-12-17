import { createRequire } from "node:module";
import { it, expect } from "vitest";
import { ProspectionDetail } from "../src/components/ProspectionDetail";
const { renderToStaticMarkup } = createRequire(import.meta.url)(
  "react-dom/server",
);
const pieces = {
  sources: [
    {
      id: "s",
      url: "https://atlas.example",
      date: "2026-12-16",
      extrait: "Catalogue",
    },
  ],
  corrections: [
    { champ: "ville", avant: "Tanger", apres: "Rabat", accuse: true },
  ],
  limites: ["Profil inaccessible"],
  invitation: {
    linkedin_invitation_status: "Ignorée",
    linkedin_invitation_motif: "Limite LinkedIn atteinte",
  },
};
it("sépare l’invitation et explique les scores", () => {
  const html = renderToStaticMarkup(
    <ProspectionDetail
      pieces={{
        ...pieces,
        evaluations: [
          {
            angle: "charges",
            score_total: 4,
            justification_appui: "Coûts connus",
          },
        ],
        motif: "Maximum",
      }}
    />,
  );
  for (const value of [
    "Catalogue",
    "Tanger",
    "Rabat",
    "Profil inaccessible",
    "Limite LinkedIn atteinte",
    "4/4",
    "Coûts connus",
    "Maximum",
  ])
    expect(html).toContain(value);
});
it("affiche uniquement la demande en orientation", () => {
  const html = renderToStaticMarkup(
    <ProspectionDetail
      pieces={{
        ...pieces,
        orientation: { nom_recherche: "Amine", sujet_metier: "Devis" },
      }}
    />,
  );
  expect(html).toContain("Amine");
  expect(html).toContain("Devis");
  expect(html).not.toContain("Score");
});
