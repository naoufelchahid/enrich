import { defineLogicFunction } from "twenty-sdk/define";
import {
  Response as TwentyResponse,
  type RoutePayload,
} from "twenty-sdk/logic-function";
import { RestApiClient, RestApiClientError } from "twenty-client-sdk/rest";
import { authorizedMember } from "./campaign-access";

type Request = { campaign_id: string; generation: number };

export async function handler(event: RoutePayload<Request>) {
  const workspace = process.env.ENRICH_WORKSPACE_ID;
  const account = process.env.ENRICH_ACCOUNT_ID;
  const base = process.env.ENRICH_ADMISSION_URL;
  const secret = process.env.ENRICH_SERVICE_SECRET;
  if (!workspace || !account || !base || !secret)
    return new TwentyResponse({ code: "unconfigured" }, { status: 503 });
  if (!authorizedMember(event.userWorkspaceId, workspace, account))
    return new TwentyResponse({ code: "forbidden" }, { status: 403 });
  const { campaign_id: id, generation } = event.body ?? {};
  if (
    !id ||
    !/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id) ||
    typeof generation !== "number" ||
    !Number.isSafeInteger(generation) ||
    generation < 1
  )
    return new TwentyResponse({ code: "invalid_request" }, { status: 422 });
  const client = new RestApiClient({
    baseUrl: process.env.ENRICH_TWENTY_INTERNAL_URL || undefined,
  });
  try {
    const record = await client.get<{
      data: { sectorCampaign: { authorizedAccount: string } };
    }>(`/rest/sectorCampaigns/${id}`);
    if (record.data.sectorCampaign.authorizedAccount !== account)
      return new TwentyResponse({ code: "forbidden" }, { status: 403 });
  } catch (error) {
    if (
      error instanceof RestApiClientError &&
      (error.status === 403 || error.status === 404)
    )
      return new TwentyResponse(
        { code: error.status === 403 ? "forbidden" : "not_found" },
        { status: error.status },
      );
    throw error;
  }
  const response = await fetch(
    base.replace(/\/$/, "") + "/" + id + "/resume-import",
    {
      method: "POST",
      headers: {
        Authorization: "Bearer " + secret,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ workspace_id: workspace, generation }),
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    },
  );
  return new TwentyResponse(await response.json(), { status: response.status });
}

export default defineLogicFunction({
  universalIdentifier: "2af218c0-5ad7-4277-be8e-799754fbbb09",
  name: "resumeSectorImport",
  httpRouteTriggerSettings: {
    path: "/recherche-par-secteur/reprendre",
    httpMethod: "POST",
    isAuthRequired: true,
  },
  handler,
});
