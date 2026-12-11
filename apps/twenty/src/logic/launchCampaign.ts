import { randomUUID } from "node:crypto";
import { defineLogicFunction } from "twenty-sdk/define";
import {
  Response as TwentyResponse,
  kv,
  type RoutePayload,
} from "twenty-sdk/logic-function";
import { RestApiClient, RestApiClientError } from "twenty-client-sdk/rest";
import { effectiveCriteria, sameCriteria, type Criteria } from "../criteria";

type RecordData = {
  id: string;
  name: string;
  criteria: Criteria;
  authorizedAccount: string;
  campaignState?: string;
  displayState?: string;
};
type Request = {
  notify_record?: boolean;
  action?: string;
  campaign_id?: string;
  criteria?: unknown;
};
type Reply = {
  status: number;
  body: { campaign_id?: string; state?: string; code?: string; field?: string };
};
type CRM = {
  get: (id: string) => Promise<RecordData | null>;
  create: (record: RecordData) => Promise<unknown>;
};
type Admit = (body: {
  workspace_id: string;
  campaign_id: string;
  criteria: Criteria;
}) => Promise<globalThis.Response>;

export async function handleLaunch(
  request: Request,
  ws: string,
  account: string,
  crm: CRM,
  admit: Admit,
): Promise<Reply> {
  const id = request.campaign_id;
  if (
    !id ||
    !/^([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})$/i.test(
      id,
    )
  )
    return { status: 422, body: { field: "campaign_id" } };
  let criteria: Criteria;
  try {
    criteria = effectiveCriteria(request.criteria);
  } catch (error) {
    return { status: 422, body: { field: (error as Error).message } };
  }
  let record = await crm.get(id);
  if (!record) {
    try {
      await crm.create({
        id,
        name: String(criteria.file_name),
        criteria,
        authorizedAccount: account,
        campaignState: "pending",
        displayState: "Admission à confirmer",
      });
    } catch (error) {
      // Une réponse perdue ou un concurrent peuvent correspondre à une création réussie.
      record = await crm.get(id);
      if (!record) throw error;
    }
    record = record ?? (await crm.get(id));
    if (!record) throw new Error("Création Twenty à confirmer");
  }
  if (record.authorizedAccount !== account)
    return { status: 403, body: { code: "forbidden" } };
  if (!sameCriteria(record.criteria, criteria))
    return {
      status: 409,
      body: { campaign_id: id, code: "criteria_conflict" },
    };
  const pending: Reply = {
    status: 200,
    body: { campaign_id: id, code: "admission_unknown" },
  };
  try {
    const response = await admit({
      workspace_id: ws,
      campaign_id: id,
      criteria: record.criteria,
    });
    if (response.status === 409)
      return {
        status: 409,
        body: { campaign_id: id, code: "criteria_conflict" },
      };
    if (response.status === 401 || response.status === 403)
      return { status: 403, body: { code: "forbidden" } };
    const data = await response.json();
    if (response.status === 503 && data.code === "admission_refused")
      return {
        status: 200,
        body: { campaign_id: id, code: "admission_refused" },
      };
    if ([200, 202].includes(response.status) && typeof data.state === "string")
      return { status: 200, body: { campaign_id: id, state: data.state } };
    return pending;
  } catch {
    return pending;
  }
}

export async function handler(event: RoutePayload<Request>) {
  const workspace = process.env.ENRICH_WORKSPACE_ID;
  const account = process.env.ENRICH_ACCOUNT_ID;
  const url = process.env.ENRICH_ADMISSION_URL;
  const secret = process.env.ENRICH_SERVICE_SECRET;
  if (!workspace || !account || !url || !secret)
    return new TwentyResponse({ code: "unconfigured" }, { status: 503 });
  // Ce jeton est injecté par l’exécuteur Twenty pour l’appel authentifié.
  const token = process.env.TWENTY_APP_ACCESS_TOKEN;
  if (!token || !event.userWorkspaceId || event.userWorkspaceId !== account)
    return new TwentyResponse({ code: "forbidden" }, { status: 403 });
  const claims = JSON.parse(
    Buffer.from(token.split(".")[1], "base64url").toString(),
  );
  if (claims.workspaceId !== workspace || claims.userWorkspaceId !== account)
    return new TwentyResponse({ code: "forbidden" }, { status: 403 });
  if (event.body?.action === "prepare")
    return new TwentyResponse({ campaign_id: randomUUID() });
  // Les fonctions locales et le navigateur peuvent joindre Twenty via deux URL différentes.
  if (process.env.ENRICH_TWENTY_INTERNAL_URL)
    process.env.TWENTY_API_URL = process.env.ENRICH_TWENTY_INTERNAL_URL;
  const client = new RestApiClient({
    baseUrl: process.env.ENRICH_TWENTY_INTERNAL_URL || undefined,
  });
  const crm: CRM = {
    async get(id) {
      try {
        return (
          await client.get<{ data: { sectorCampaign: RecordData } }>(
            `/rest/sectorCampaigns/${id}`,
          )
        ).data.sectorCampaign;
      } catch (error) {
        if (error instanceof RestApiClientError && error.status === 404)
          return null;
        throw error;
      }
    },
    create(record) {
      return client.post("/rest/sectorCampaigns", record);
    },
  };
  const receiptKey =
    "launch-receipt/" + account + "/" + event.body?.campaign_id;
  if (event.body?.action === "receive") {
    const receipt = await kv.get<{ at: number; code: string }>(receiptKey);
    if (receipt) await kv.delete(receiptKey);
    return new TwentyResponse(
      receipt && Date.now() - receipt.at < 60000 ? { code: receipt.code } : {},
    );
  }
  const result = await handleLaunch(
    event.body ?? {},
    workspace,
    account,
    crm,
    (body) =>
      fetch(url, {
        method: "POST",
        headers: {
          Authorization: "Bearer " + secret,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(10000),
        redirect: "error",
      }),
  );
  if (event.body?.notify_record && result.body.code === "admission_refused") {
    // La fiche consomme ce retour une fois avant de suivre la projection persistante.
    try {
      await kv.set(receiptKey, { at: Date.now(), code: result.body.code });
    } catch {
      /* Le refus confirmé et l’ID restent disponibles dans la réponse. */
    }
  }
  return new TwentyResponse(result.body, { status: result.status });
}
export default defineLogicFunction({
  universalIdentifier: "0bda9064-85d7-4762-b238-61d068792ab5",
  name: "launchSectorCampaign",
  httpRouteTriggerSettings: {
    path: "/recherche-par-secteur/lancer",
    httpMethod: "POST",
    isAuthRequired: true,
  },
  handler,
});
