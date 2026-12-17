import { useEffect, useRef, useState } from "react";
import { closeSidePanel, useRecordId } from "twenty-sdk/front-component";
import {
  crm,
  launch,
  states,
  campaignDate,
  campaignReason,
  campaignStatus,
  type Campaign,
} from "./campaign-client";

import { CriteriaSummary } from "./CriteriaSummary";
import { CampaignResults } from "./CampaignResults";
const stages: Record<string, string> = {
  collecte: "Collecte",
  normalisation: "Filtrage des e-mails",
  qualite: "Vérification des e-mails",
  importation: "Import",
  verification_import: "Vérification de l’import",
  execution: "Exécution",
  lancement: "Lancement",
};

export function CampaignRecord({
  panel = false,
  initialView = panel ? "fiche" : "bilan",
}: { panel?: boolean; initialView?: "fiche" | "bilan" } = {}) {
  const id = useRecordId();
  if (!id)
    return <p>Ouvrez le bilan avec la commande « Suivi » de cette fiche.</p>;
  return (
    <CampaignContent key={id} id={id} panel={panel} initialView={initialView} />
  );
}

function CampaignContent({
  id,
  panel,
  initialView,
}: {
  id: string;
  panel: boolean;
  initialView: "fiche" | "bilan";
}) {
  const launchLock = useRef(false);
  const [view, setView] = useState<"fiche" | "bilan">(initialView);
  const heading = useRef<HTMLHeadingElement>(null);
  const [record, setRecord] = useState<Campaign>();
  const [refusalReason, setRefusalReason] = useState("");
  const [feedback, setFeedback] = useState("");
  const resumeLock = useRef("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let alive = true;
    setFeedback("");
    setView(initialView);
    void crm
      .post<{ code?: string }>("/s/recherche-par-secteur/lancer", {
        action: "receive",
        campaign_id: id,
      })
      .then((receipt) => {
        if (alive && receipt.code === "admission_refused")
          setFeedback("Échec au lancement");
      })
      .catch(() => {});
    let timer: ReturnType<typeof setTimeout>;
    async function read() {
      try {
        const response = await crm.get<{ data: { sectorCampaign: Campaign } }>(
          `/rest/sectorCampaigns/${id}`,
        );
        if (alive) setRecord(response.data.sectorCampaign);
      } catch {
        if (alive) {
          setRecord(undefined);
          setFeedback("Actualisation indisponible.");
        }
      } finally {
        if (alive) timer = setTimeout(read, 4000);
      }
    }
    void read();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [id, initialView]);
  useEffect(() => {
    if (record?.id === id) heading.current?.focus?.();
  }, [id, view, record?.id]);
  if (!record || record.id !== id)
    return <p role="status">{feedback || "Chargement…"}</p>;
  const state = states[record.campaignState ?? ""];
  return (
    <section className="campaign-detail">
      {panel && (
        <nav aria-label="Vues de campagne" className="campaign-tabs">
          <button className="ev-btn" onClick={() => void closeSidePanel()}>
            Campagnes sectorielles
          </button>
          <button
            className="ev-btn"
            aria-current={view === "fiche" ? "page" : undefined}
            onClick={() => setView("fiche")}
          >
            Fiche
          </button>
          <button
            className="ev-btn"
            aria-current={view === "bilan" ? "page" : undefined}
            onClick={() => setView("bilan")}
          >
            Bilan
          </button>
        </nav>
      )}
      <header className="campaign-record-header">
        <h1 tabIndex={-1} ref={heading}>
          {view === "fiche" ? "Fiche" : "Bilan"} · {record.name}
        </h1>
        <div className="campaign-record-meta">
          {view === "fiche" ? (
            <p>
              {record.createdAt
                ? "Créée le " + campaignDate(record.createdAt)
                : "Date de création indisponible"}
            </p>
          ) : (
            <p>
              {record.startedAt
                ? "Démarrage · " +
                  campaignDate(record.startedAt) +
                  " (Casablanca)"
                : "En attente de démarrage"}
            </p>
          )}
          <p role="status">
            <span
              className="ev-badge campaign-status"
              data-state={
                record.failureReason === "launch" ||
                (feedback === "Échec au lancement" && !state)
                  ? "failed"
                  : record.campaignState
              }
            >
              {campaignStatus(record, feedback || undefined)}
            </span>
          </p>
        </div>
      </header>
      {feedback === "Échec au lancement" && !state && refusalReason && (
        <p role="status">{refusalReason}</p>
      )}
      {record.failedStage && (
        <p>
          Étape en échec · {stages[record.failedStage] ?? record.failedStage}
        </p>
      )}
      {campaignReason(record) && <p>{campaignReason(record)}</p>}
      {record.importRecovery && (
        <p>
          {record.importRecovery.reason && (
            <>{record.importRecovery.reason} · </>
          )}
          {record.importRecovery.operation && (
            <>{record.importRecovery.operation} · </>
          )}
          {record.importRecovery.checks > 0 && (
            <>Vérifications effectuées {record.importRecovery.checks}/3 · </>
          )}
          {record.importRecovery.remaining == null
            ? "Nombre de contacts restants inconnu"
            : `${record.importRecovery.remaining} contact(s) restant(s)`}
        </p>
      )}
      {!!record.importRecovery?.refusals?.length && (
        <ul aria-label="Écritures refusées">
          {record.importRecovery.refusals.map((refusal) => (
            <li key={refusal.operation}>
              {refusal.source_rank == null
                ? "Ligne historique"
                : `Ligne ${refusal.source_rank + 1}`}{" "}
              · {refusal.operation} · {refusal.reason}
            </li>
          ))}
        </ul>
      )}
      {record.campaignState === "suspended" &&
        record.importRecovery?.recoverable !== false &&
        record.importRecovery && (
          <section aria-label="Reprise de l’import">
            <p id="resume-help">
              La reprise vérifie les écritures incertaines avant de poursuivre
              les contacts restants.
            </p>
            <button
              className="ev-btn"
              aria-describedby="resume-help"
              disabled={
                busy ||
                resumeLock.current ===
                  id + "/" + record.importRecovery.generation
              }
              onClick={async () => {
                const generation = record.importRecovery!.generation;
                const key = id + "/" + generation;
                if (resumeLock.current === key) return;
                resumeLock.current = key;
                setBusy(true);
                setFeedback("Vérification de l’import en cours…");
                try {
                  await crm.post("/s/recherche-par-secteur/reprendre", {
                    campaign_id: id,
                    generation,
                  });
                  setFeedback("Reprise de l’import admise.");
                } catch {
                  resumeLock.current = "";
                  setFeedback(
                    "Confirmation indisponible. Vous pouvez réessayer.",
                  );
                } finally {
                  setBusy(false);
                }
              }}
            >
              {busy ? "Reprise en cours…" : "Reprendre l’import"}
            </button>
          </section>
        )}
      {record.importRecovery && feedback && <p role="status">{feedback}</p>}
      {!state &&
        record.failureReason !== "launch" &&
        feedback !== "Échec au lancement" &&
        !Object.values(states).includes(feedback) && (
          <section aria-label="Admission de la campagne">
            <p id="retry-help">
              L’admission reste à confirmer. Réessayez avec les critères
              enregistrés pour cette même campagne.
            </p>
            <button
              className="ev-btn"
              aria-describedby="retry-help"
              disabled={busy}
              onClick={async () => {
                if (launchLock.current) return;
                launchLock.current = true;
                setBusy(true);
                setFeedback("Confirmation du lancement en cours…");
                try {
                  const result = await launch(record.id, record.criteria);
                  setRefusalReason(result.reason ?? "");
                  setFeedback(
                    result.code === "admission_refused"
                      ? "Échec au lancement"
                      : (states[result.state ?? ""] ?? "Admission à confirmer"),
                  );
                } catch {
                  setFeedback("Admission à confirmer");
                } finally {
                  launchLock.current = false;
                  setBusy(false);
                }
              }}
            >
              {busy ? "Lancement en cours…" : "Réessayer le lancement"}
            </button>
          </section>
        )}
      {view === "fiche" ? (
        <CriteriaSummary criteria={record.criteria} />
      ) : (
        <CampaignResults record={record} />
      )}
    </section>
  );
}
