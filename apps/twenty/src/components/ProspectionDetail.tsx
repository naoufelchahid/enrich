import type { Suivi } from "../logic/prospection";
import {
  ProspectionMessages,
  type VersionMessage,
} from "./ProspectionMessages";
import { ProspectionEvidence, type Pieces } from "./ProspectionEvidence";

export function ProspectionDetail({
  suivi,
  pieces,
  messages = [],
  motif,
}: {
  suivi?: Suivi;
  pieces?: Pieces;
  messages?: VersionMessage[];
  motif?: string | null;
}) {
  return (
    <article>
      <h2>Détail du parcours</h2>
      {suivi && (
        <section>
          <h3>{suivi.statut}</h3>
          {suivi.statut === "Envoyé" && (
            <p>
              Acceptation confirmée par le fournisseur. Livraison non vérifiée.
            </p>
          )}
          {suivi.report === "en_attente" && <p>Report en attente</p>}
          {suivi.echeance && <p>Prochaine reprise le {suivi.echeance}</p>}
          {suivi.tentatives.map((t) => (
            <details key={t.tentative_id} open>
              <summary>
                Tentative {t.tentative_id} · {t.date_tentative} · {t.cible}
              </summary>
              <p>
                {t.motif} · {t.reference_fournisseur}
              </p>
              <p>
                Action suivante · {t.suite} · Reprises effectuées ·{" "}
                {t.rang ?? 0}
              </p>
              {t.verification && (
                <p>Vérification · {t.verification.resultat_verification}</p>
              )}
              <ul>
                {Object.entries(t.controles).map(([nom, ok]) => (
                  <li key={nom}>
                    {nom.replaceAll("_", " ")} ·{" "}
                    {ok === null ? "non vérifié" : ok ? "oui" : "non"}
                  </li>
                ))}
              </ul>
            </details>
          ))}
          {suivi.evenements?.map((e, i) => (
            <p key={i}>
              {e.date} · {e.motif} {e.incident}
            </p>
          ))}
        </section>
      )}
      {pieces && <ProspectionEvidence pieces={pieces} />}
      <ProspectionMessages messages={messages} motif={motif} />
    </article>
  );
}
