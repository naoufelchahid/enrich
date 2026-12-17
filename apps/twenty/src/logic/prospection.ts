export const statuts = [
  "Non sélectionné",
  "Prêt à envoyer",
  "En traitement",
  "En attente",
  "Envoyé",
  "Bloqué",
  "À examiner",
  "Erreur de rédaction",
  "Refus destinataire",
  "Incident expéditeur",
] as const;

export type Suivi = {
  statut: (typeof statuts)[number];
  report?: string | null;
  echeance?: string | null;
  evenements?: { date: string; motif: string; incident?: string | null }[];
  tentatives: {
    tentative_id?: string;
    reference_fournisseur?: string | null;
    motif: string | null;
    suite: string;
    cible?: string;
    date_tentative?: string;
    rang?: number;
    verification?: { resultat_verification: string };
    controles: Record<string, boolean | null>;
  }[];
};

export function resolution(
  etape: string,
  revision: number,
  operation: string,
  preuve: string,
  version: string,
) {
  if (
    etape !== "examen" ||
    !preuve.trim() ||
    !version ||
    !operation ||
    !Number.isInteger(revision) ||
    revision < 1
  )
    throw new Error("Résolution indisponible");
  return { operation, revision, preuve, version };
}
