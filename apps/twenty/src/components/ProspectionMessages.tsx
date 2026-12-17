export type VersionMessage = {
  revision: number;
  version: number;
  cible: string;
  objet: string;
  corps: string;
  verdict: "accepted" | "rejected" | "examen" | null;
  motif: string | null;
  observations: {
    passage: string;
    faiblesse: string;
    consequence: string;
    action: string;
  }[];
};

const libelles = {
  accepted: "Validé",
  rejected: "Refusé",
  examen: "À examiner",
};
export function ProspectionMessages({
  messages,
  motif,
}: {
  messages: VersionMessage[];
  motif?: string | null;
}) {
  if (!messages.length && !motif) return null;
  return (
    <section>
      <h3>Messages et relectures</h3>
      {motif && <p role="status">{motif}</p>}
      {messages.map((m) => (
        <details
          key={m.revision + "-" + m.version}
          open={m === messages.at(-1)}
        >
          <summary>
            Révision {m.revision} · V{m.version} ·{" "}
            {m.verdict ? libelles[m.verdict] : "En attente de relecture"}
          </summary>
          <p>À {m.cible}</p>
          <strong>{m.objet}</strong>
          <p style={{ whiteSpace: "pre-wrap" }}>{m.corps}</p>
          {m.motif && <p>{m.motif}</p>}
          <ol>
            {m.observations.map((o, i) => (
              <li key={i}>
                <q>{o.passage}</q> — {o.faiblesse}
                <p>{o.consequence}</p>
                <strong>{o.action}</strong>
              </li>
            ))}
          </ol>
        </details>
      ))}
    </section>
  );
}
