import { AppPath, navigate } from "twenty-sdk/front-component";
import { RestApiClient } from "twenty-client-sdk/rest";
import type { Criteria } from "./CampaignForm";

export type Counters = Partial<
  Record<
    | "rows"
    | "submitted"
    | "good_contacts"
    | "good_with_linkedin"
    | "missing_emails"
    | "batch_duplicates"
    | "existing_contacts"
    | "import_refusals"
    | "created_people"
    | "created_companies"
    | "created_with_linkedin",
    number
  >
> & {
  coverage?: Record<string, number>;
  categories?: Record<string, number>;
};

export type Campaign = {
  id: string;
  name: string;
  criteria: Criteria;
  campaignState: string | null;
  failureReason?: string;
  runId?: string;
  createdAt?: string;
  acceptedAt?: string;
  startedAt?: string;
  finishedAt?: string;
  failedStage?: string;
  archivedAt?: string;
  retentionState?: string;
  counters?: Counters;
  createdPeople?: string[];
};
export const states: Record<string, string> = {
  queued: "En attente",
  starting: "Démarrage en cours",
  running: "En cours",
  reconciling: "En échec — réconciliation en cours",
  failed: "En échec",
  partial: "Terminée avec erreurs d’import",
  succeeded: "Terminée",
};
export const crm = new RestApiClient();
export async function prepareSubmission() {
  const result = await crm.post<{ campaign_id: string }>(
    "/s/recherche-par-secteur/lancer",
    { action: "prepare" },
  );
  return result.campaign_id;
}

export async function launch(
  id: string,
  criteria: Criteria,
  notifyRecord = false,
) {
  return crm.post<{ campaign_id: string; state?: string; code?: string }>(
    "/s/recherche-par-secteur/lancer",
    { campaign_id: id, criteria, notify_record: notifyRecord },
  );
}
export function openRecord(id: string, objectNameSingular = "sectorCampaign") {
  return navigate(AppPath.RecordShowPage, {
    objectNameSingular,
    objectRecordId: id,
  });
}

export function waitingReason(reason?: string) {
  return (
    (
      {
        start_timeout: "Confirmation du démarrage en attente",
        run_timeout:
          "Vérification de l’arrêt du traitement et des écritures engagées",
        interrupted: "Vérification des écritures après interruption",
        start_failed: "Échec au démarrage",
        launch: "Échec au lancement",
      } as Record<string, string>
    )[reason ?? ""] ?? reason
  );
}
