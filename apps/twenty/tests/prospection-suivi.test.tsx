import { join } from "node:path";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { it, expect } from "vitest";
import { ProspectionDetail } from "../src/components/ProspectionDetail";
import { statuts, resolution } from "../src/logic/prospection";
const { renderToStaticMarkup } = createRequire(import.meta.url)(
  "react-dom/server",
);
it("conserve le motif et la référence pendant un report tardif", () => {
  expect(new Set(statuts).size).toBe(10);
  for (const statut of statuts) {
    const html = renderToStaticMarkup(
      <ProspectionDetail
        suivi={{
          statut,
          report: "en_attente",
          tentatives: [
            {
              tentative_id: "t1",
              motif: "Contrôle effectué",
              reference_fournisseur: "r1",
              suite: "consigner",
              controles: { historique_complet: true },
            },
          ],
        }}
      />,
    );
    for (const mot of [
      statut,
      "r1",
      "Contrôle effectué",
      "Report en attente",
      "consigner",
    ])
      expect(html).toContain(mot);
  }
});
it("ne résout jamais une incertitude par une soumission", () => {
  expect(() => resolution("incertain", 1, "o", "preuve", "v2")).toThrow();
  expect(resolution("examen", 1, "o", "preuve", "v2")).toEqual({
    operation: "o",
    revision: 1,
    preuve: "preuve",
    version: "v2",
  });
});


const dossier = process.env.ENRICH_RECETTE_SC005;
if (dossier) {
  it.each(["avant_engagement", "apres_appel", "avant_report"])(
    "SC-005 retrouve la référence après %s",
    (cas) => {
      const debut = performance.now();
      const { suivi, secondes } = JSON.parse(
        readFileSync(join(dossier, cas + ".json"), "utf8"),
      );
      const html = renderToStaticMarkup(<ProspectionDetail suivi={suivi} />);
      for (const preuve of ["Envoyé", "Accepté", "r1", "Livraison non vérifiée"])
        expect(html).toContain(preuve);
      const total = secondes * 1000 + performance.now() - debut;
      console.log("SC-005", cas, total, "ms");
      expect(total).toBeLessThan(120000);
    },
  );
}
