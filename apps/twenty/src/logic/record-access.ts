import { RestApiClient, RestApiClientError } from "twenty-client-sdk/rest";
import { Response } from "twenty-sdk/logic-function";
import { authorizedMember } from "./campaign-access";

export const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
export type Kind = "people" | "companies";

export function recordAccess(member: string | null | undefined) {
  const workspace = process.env.ENRICH_WORKSPACE_ID;
  const account = process.env.ENRICH_ACCOUNT_ID;
  if (!workspace || !account || !authorizedMember(member, workspace, account))
    return;
  return {
    workspace,
    account,
    client: new RestApiClient({
      baseUrl: process.env.ENRICH_TWENTY_INTERNAL_URL || undefined,
    }),
  };
}

export function failure(error: unknown) {
  if (error instanceof RestApiClientError)
    return new Response(
      { code: "record_unavailable" },
      { status: error.status ?? 502 },
    );
  throw error;
}
