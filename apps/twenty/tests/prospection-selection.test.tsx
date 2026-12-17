import { expect, it } from "vitest";
import { statuts } from "../src/logic/prospection";
import {
  commande,
  ancienne,
  projeter,
} from "../src/logic/prospection-selection";
import { Liste } from "../src/components/ProspectionPanel";
import { createRequire } from "node:module";
const { renderToStaticMarkup } = createRequire(import.meta.url)(
  "react-dom/server",
);
it("ignore Dernier essai et les campagnes", () => {
  expect(ancienne({ id: "a", sectorSendStatus: "SENT" }).statut).toBe(
    statuts[0],
  );
  expect(statuts).toHaveLength(10);
  const rows = ["a", "b"].map((id) => ancienne({ id }));
  expect(commande(rows, "selectionner", "op").personnes).toHaveLength(2);
  expect(commande(rows.slice(0, 1), "retirer", "op").personnes).toHaveLength(1);
  const html = renderToStaticMarkup(
    <Liste lignes={rows} choix={[]} changer={() => {}} ouvrir={() => {}} />,
  );
  expect(html).toContain("Détail");
  expect(html).toContain("Non sélectionné");
});
it("préserve un retrait tardif", async () => {
  const r = {
    ok: true,
    id: "a",
    motif: "Tentative déjà engagée",
    statut: "En traitement",
    version: 2,
  };
  expect(await projeter({} as never, r)).toEqual(r);
});
it("réconcilie une réponse perdue sans écraser un choix concurrent", async () => {
  const r = {
    id: "a",
    operation: "op",
    version: 1,
    statut: "Prêt à envoyer",
    ok: true,
  };
  let appels = 0;
  let person = {
    id: "a",
    prospectionVersion: 0,
    prospectionStatus: "NONE",
    prospectionHistory: [] as (typeof r)[],
  };
  const client = {
    get: async () => ({ data: { person } }),
    patch: async (
      _url: string,
      body: Partial<typeof person>,
      options: { query: { filter: string } },
    ) => {
      appels++;
      expect(options.query.filter).toContain("prospectionStatus[eq]:NONE");
      expect(options.query.filter).toContain("prospectionVersion[eq]:0");
      person = { ...person, ...body };
      throw new Error("accusé perdu");
    },
  };
  expect(await projeter(client as never, r)).toEqual(r);
  expect(await projeter(client as never, r)).toEqual(r);
  const autre = await projeter(client as never, { ...r, operation: "autre" });
  expect(autre.motif).toContain("en attente");
  expect(appels).toBe(1);
});
