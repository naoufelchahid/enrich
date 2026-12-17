import type { RestApiClient } from "twenty-client-sdk/rest";
import { statuts } from "./prospection";
const codes = [
  "NONE",
  "READY",
  "ACTIVE",
  "WAITING",
  "SENT",
  "BLOCKED",
  "REVIEW",
  "WRITING_ERROR",
  "RECIPIENT_REFUSAL",
  "SENDER_ERROR",
];
export type Personne = {
  id: string;
  name?: { firstName?: string; lastName?: string };
  prospectionVersion?: number | null;
  prospectionStatus?: string | null;
  prospectionHistory?: Resultat[] | null;
  sectorSendStatus?: string;
};
export type Ligne = {
  id: string;
  nom?: string;
  statut: string;
  version: number;
  motif?: string | null;
};
export type Resultat = Ligne & {
  ok: boolean;
  operation?: string;
  generation?: number;
  date?: string;
};
export function ancienne(p: Personne): Ligne {
  return {
    id: p.id,
    nom:
      [p.name?.firstName, p.name?.lastName].filter(Boolean).join(" ") || p.id,
    version: p.prospectionVersion ?? 0,
    statut: statuts[codes.indexOf(p.prospectionStatus ?? "NONE")] ?? statuts[0],
  };
}
export function commande(
  rows: Ligne[],
  action: "selectionner" | "retirer",
  operation: string,
) {
  return {
    operation,
    action,
    personnes: rows.map(({ id, version }) => ({ id, version })),
  };
}
export async function projeter(
  client: RestApiClient,
  r: Resultat,
): Promise<Resultat> {
  if (!r.ok || r.motif === "Tentative déjà engagée") return r;
  const lire = async () =>
    (await client.get<{ data: { person: Personne } }>("/rest/people/" + r.id))
      .data.person;
  const attente = {
    ...r,
    motif: [r.motif, "Report Twenty en attente"].filter(Boolean).join(" · "),
  };
  try {
    const p = await lire();
    if (p.id !== r.id) return attente;
    const confirme = (f: Personne) =>
      f.id === r.id &&
      f.prospectionHistory?.some(
        (e) => e.operation === r.operation && e.version === r.version,
      );
    if (confirme(p)) return r;
    if ((p.prospectionVersion ?? 0) !== r.version - 1) return attente;
    const code = codes[statuts.findIndex((s) => s === r.statut)];
    if (!code || !codes.includes(p.prospectionStatus ?? "NONE")) return attente;
    const v =
      p.prospectionVersion == null
        ? "[is]:NULL"
        : "[eq]:" + p.prospectionVersion;
    const status =
      p.prospectionStatus == null ? "[is]:NULL" : "[eq]:" + p.prospectionStatus;
    try {
      const res = await client.patch<{
        data: { updatePeople: { id: string }[] };
      }>(
        "/rest/people",
        {
          prospectionStatus: code,
          prospectionVersion: r.version,
          prospectionHistory: [...(p.prospectionHistory ?? []), r],
        },
        {
          query: {
            filter:
              "and(id[eq]:" +
              r.id +
              ",prospectionVersion" +
              v +
              ",prospectionStatus" +
              status +
              ")",
          },
        },
      );
      if (
        res.data.updatePeople.length !== 1 ||
        res.data.updatePeople[0].id !== r.id
      )
        return attente;
    } catch {
      /* L'accusé peut avoir été perdu. */
    }
    return confirme(await lire()) ? r : attente;
  } catch {
    return attente;
  }
}
