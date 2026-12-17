import { defineLogicFunction } from "twenty-sdk/define";
import { Response, type RoutePayload } from "twenty-sdk/logic-function";
import { recordAccess, uuid, type Kind } from "./record-access";

type Request = { kind: Kind; id: string; displayed?: Record<string, string> };

export async function handler(event: RoutePayload<Request>) {
  const access = recordAccess(event.userWorkspaceId);
  if (!access) return new Response({}, { status: 403 });
  const { kind, id, displayed } = event.body ?? {};
  if (!id || !kind || !["people", "companies"].includes(kind) || !uuid.test(id))
    return new Response({}, { status: 422 });
  const base = process.env.ENRICH_ADMISSION_URL;
  const secret = process.env.ENRICH_SERVICE_SECRET;
  if (!base || !secret) return new Response({}, { status: 503 });
  const url = new URL(
    `records/${kind}/${id}/backfill`,
    base.replace(/\/$/, ""),
  );
  const response = await fetch(url, {
    method: "POST",
    redirect: "error",
    signal: AbortSignal.timeout(15000),
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + secret,
      "X-Twenty-Token": process.env.TWENTY_APP_ACCESS_TOKEN!,
    },
    body: JSON.stringify({
      workspace_id: access.workspace,
      account_id: access.account,
      displayed,
    }),
  });
  return new Response(await response.json(), { status: response.status });
}
export default defineLogicFunction({
  universalIdentifier: "a26c2467-be41-4a6f-84ef-a8ad21ff5f05",
  name: "backfillSectorRecord",
  httpRouteTriggerSettings: {
    path: "/recherche-par-secteur/rattrapage",
    httpMethod: "POST",
    isAuthRequired: true,
  },
  handler,
});
