export type Pieces = {
  sources: { id: string; url: string; date: string; extrait: string }[];
  corrections: {
    champ: string;
    avant: string | null;
    apres: string;
    accuse: boolean;
    rejet?: string;
  }[];
  limites: string[];
  motif?: string | null;
  evaluations?: {
    angle: string;
    score_total: number | null;
    justification_appui: string | null;
    justification_lien?: string | null;
    motif_exclusion?: string | null;
  }[];
  orientation?: { nom_recherche: string; sujet_metier: string };
  invitation?: {
    linkedin_invitation_status: string;
    linkedin_invitation_motif?: string | null;
    linkedin_invitation_date?: string | null;
    linkedin_invitation_reference?: string | null;
  };
};

export function ProspectionEvidence({ pieces: p }: { pieces: Pieces }) {
  const i = p.invitation;
  return (
    <>
      <section aria-label="Justification">
        {p.orientation ? (
          <>
            <h3>Orientation vers l’entreprise</h3>
            <p>
              {p.orientation.nom_recherche} — {p.orientation.sujet_metier}
            </p>
          </>
        ) : p.evaluations?.length ? (
          <table>
            <caption>Évaluation commerciale</caption>
            <thead>
              <tr>
                <th>Angle</th>
                <th>Score</th>
                <th>Justification</th>
              </tr>
            </thead>
            <tbody>
              {p.evaluations.map((e) => (
                <tr key={e.angle}>
                  <th scope="row">{e.angle}</th>
                  <td>
                    {e.score_total === null
                      ? "Non évalué"
                      : e.score_total + "/4"}
                  </td>
                  <td>
                    {[
                      e.justification_appui,
                      e.justification_lien,
                      e.motif_exclusion,
                    ]
                      .filter(Boolean)
                      .join(" ")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
        {p.motif && <p>{p.motif}</p>}
        <h3>Sources consultées</h3>
        {p.sources.map((s) => (
          <p key={s.id}>
            {/^https?:\/\//i.test(s.url) ? (
              <a href={s.url} target="_blank" rel="noreferrer">
                {s.id}
              </a>
            ) : (
              s.id
            )}{" "}
            · {s.date} — {s.extrait}
          </p>
        ))}
        <h3>Corrections Twenty</h3>
        {p.corrections.map((c, k) => (
          <p key={k}>
            {c.champ} · {c.avant ?? "Vide"} → {c.apres} ·{" "}
            {c.accuse ? "Confirmée" : (c.rejet ?? "Non confirmée")}
          </p>
        ))}
        {p.limites.length > 0 && (
          <>
            <h3>Limites de la collecte</h3>
            <ul>
              {p.limites.map((l, k) => (
                <li key={k}>{l}</li>
              ))}
            </ul>
          </>
        )}
      </section>
      <aside aria-label="Invitation LinkedIn">
        <h3>Invitation LinkedIn</h3>
        {i
          ? [
              i.linkedin_invitation_status,
              i.linkedin_invitation_motif,
              i.linkedin_invitation_date,
              i.linkedin_invitation_reference,
            ]
              .filter(Boolean)
              .join(" · ")
          : "Aucune demande enregistrée"}
      </aside>
    </>
  );
}
