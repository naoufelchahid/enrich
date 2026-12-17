import { createRequire } from "node:module";
import { it, expect } from "vitest";
import { ProspectionDetail } from "../src/components/ProspectionDetail";
const { renderToStaticMarkup } = createRequire(import.meta.url)(
  "react-dom/server",
);
it.each(["Erreur de rédaction", "Profil retiré", "Contexte incertain"])(
  "explique l’arrêt %s",
  (motif) => {
    const html = renderToStaticMarkup(
      <ProspectionDetail
        motif={motif}
        messages={[
          {
            revision: 2,
            version: 3,
            cible: "contact@atlas.example",
            objet: "Capacité",
            corps: "Bonjour",
            verdict: "rejected",
            motif: "Deux demandes",
            observations: [
              {
                passage: "Dernière ligne",
                faiblesse: "Double question",
                consequence: "Suite ambiguë",
                action: "Garder la première",
              },
            ],
          },
        ]}
      />,
    );
    for (const texte of [
      motif,
      "V3",
      "Deux demandes",
      "Dernière ligne",
      "Suite ambiguë",
      "Garder la première",
      "Refusé",
    ])
      expect(html).toContain(texte);
    expect(html).not.toContain("Envoyé");
  },
);
