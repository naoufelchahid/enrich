import { useEffect, useState } from "react";
import { useRecordId } from "twenty-sdk/front-component";
import {
  crm,
  launch,
  openRecord,
  states,
  waitingReason,
  type Campaign,
} from "./campaign-client";

import { groups } from "./CampaignForm";
import { CampaignResults } from "./CampaignResults";
const labels: Record<string, string> = Object.assign(
  {},
  ...groups.map(([, fields]) => fields),
);
const stages: Record<string, string> = {
  collecte: "Collecte",
  normalisation: "Filtrage des e-mails",
  qualite: "Vérification des e-mails",
  importation: "Import",
  lancement: "Lancement",
};

export function CampaignRecord() {
  const id = useRecordId();
  const [record, setRecord] = useState<Campaign>();
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!id) return;
    let alive = true;
    setFeedback("");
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
  }, [id]);
  if (!id)
    return <p>Ouvrez le bilan avec la commande « Suivi » de cette fiche.</p>;
  if (!record || record.id !== id)
    return <p role="status">{feedback || "Chargement…"}</p>;
  const state = states[record.campaignState ?? ""];
  return (
    <section>
      <h1>{record.name}</h1>
      <p role="status">
        {record.failureReason === "launch"
          ? "Échec au lancement"
          : (state ?? (feedback || "Admission à confirmer"))}
      </p>
      {record.failedStage && (
        <p>
          Étape en échec · {stages[record.failedStage] ?? record.failedStage}
        </p>
      )}
      {record.campaignState === "queued" && record.failureReason && (
        <p>La réconciliation de la campagne précédente retient le créneau.</p>
      )}
      {record.failureReason && record.failureReason !== "launch" && (
        <p>{waitingReason(record.failureReason)}</p>
      )}
      {!state && !Object.values(states).includes(feedback) && (
        <button
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            try {
              const result = await launch(record.id, record.criteria);
              setFeedback(
                result.code === "admission_refused"
                  ? "Échec au lancement"
                  : (states[result.state ?? ""] ?? "Admission à confirmer"),
              );
            } catch {
              setFeedback("Admission à confirmer");
            } finally {
              setBusy(false);
            }
          }}
        >
          Réessayer le lancement
        </button>
      )}
      <button onClick={() => void openRecord(record.id)}>
        Ouvrir la fiche complète
      </button>
      <CampaignResults record={record} />
      <h2>Chronologie</h2>
      <dl>
        {Object.entries({
          Création: record.createdAt,
          Admission: record.acceptedAt,
          Démarrage: record.startedAt,
          Fin: record.finishedAt,
          Archivage: record.archivedAt,
        })
          .filter(([, date]) => date)
          .map(([label, date]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>
                <time dateTime={date}>
                  {new Date(date!).toLocaleString("fr-FR")}
                </time>
              </dd>
            </div>
          ))}
        <div>
          <dt>Archive brute</dt>
          <dd>{record.retentionState ?? "Aucune archive publiée"}</dd>
        </div>
      </dl>
      <h2>Critères de recherche</h2>
      <dl>
        {Object.entries(record.criteria ?? {}).map(([key, value]) => (
          <div key={key}>
            <dt>{labels[key] ?? key}</dt>
            <dd>
              {Array.isArray(value) ? value.join(", ") || "Aucun" : value}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
