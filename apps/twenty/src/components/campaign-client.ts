import { AppPath, navigate } from "twenty-sdk/front-component";
import { RestApiClient, RestApiClientError } from "twenty-client-sdk/rest";
import type { Criteria, SubmissionResult } from "./CampaignForm";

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
    | "uncertain_operations"
    | "remaining"
    | "created_companies"
    | "created_with_linkedin",
    number | null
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
  importRecovery?: {
    generation: number;
    recoverable?: boolean;
    operation?: string;
    remaining?: number;
    checks: number;
    refusals?: {
      source_rank: number | null;
      operation: string;
      reason: string;
    }[];
    reason?: string;
  };
  createdPeople?: string[];
};
export const states: Record<string, string> = {
  suspended: "Import suspendu",
  queued: "En attente",
  starting: "Démarrage en cours",
  running: "En cours",
  reconciling: "En échec — réconciliation en cours",
  failed: "En échec",
  partial: "Terminée avec erreurs d’import",
  succeeded: "Terminée",
};
export function campaignStatus(
  record: Campaign,
  fallback = "Admission à confirmer",
) {
  if (record.failureReason === "launch") return "Échec au lancement";
  if (
    record.campaignState === "suspended" &&
    record.importRecovery?.recoverable !== false
  )
    return "Import interrompu · reprise possible";
  return states[record.campaignState ?? ""] ?? fallback;
}

export function campaignReason(record: Campaign) {
  if (!record.failureReason || record.failureReason === "launch") return "";
  const reason = waitingReason(record.failureReason);
  return record.campaignState === "queued"
    ? "La campagne précédente est en réconciliation · " + reason
    : reason;
}

export function campaignDate(value: string) {
  return new Date(value).toLocaleString("fr-FR", {
    timeZone: "Africa/Casablanca",
  });
}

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
  try {
    return await crm.post<SubmissionResult>("/s/recherche-par-secteur/lancer", {
      campaign_id: id,
      criteria,
      notify_record: notifyRecord,
    });
  } catch (error) {
    const reason = refusalReason(error);
    if (!reason) throw error;
    return { campaign_id: id, code: "admission_refused", reason };
  }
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

function refusalReason(error: unknown) {
  if (!(error instanceof RestApiClientError)) return;
  const reasons: Record<number, string> = {
    401: "Connexion requise.",
    403: "Accès refusé pour ce compte.",
    409: "Les critères diffèrent de la demande enregistrée.",
    422: "Critères de campagne invalides.",
  };
  return reasons[error.status ?? 0];
}

// Une ouverture du formulaire possède une demande, même avant l’attribution de son UUID.
export function createSubmission(prepare = prepareSubmission, send = launch) {
  let id: string;
  let snapshot: Criteria;
  let pending: ReturnType<typeof launch> | undefined;
  let terminal: Awaited<ReturnType<typeof launch>> | undefined;
  return (criteria: Criteria) => {
    if (terminal) return Promise.resolve(terminal);
    if (pending) return pending;
    snapshot ??= structuredClone(criteria);
    pending = (async () => {
      let result: SubmissionResult;
      try {
        id ||= await prepare();
        result = await send(id, snapshot, true);
      } catch (error) {
        const reason = refusalReason(error);
        if (!reason) throw error;
        result = { campaign_id: id ?? "", code: "admission_refused", reason };
      }
      if (result.state || result.code === "admission_refused")
        terminal = result;
      return result;
    })().finally(() => {
      pending = undefined;
    });
    return pending;
  };
}
