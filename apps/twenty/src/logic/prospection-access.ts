import { defineLogicFunction } from "twenty-sdk/define";
import { Response, type RoutePayload } from "twenty-sdk/logic-function";
import { recordAccess, uuid, failure } from "./record-access";

import { projeter, type Resultat } from "./prospection-selection";
type Commande = {
  route:
    | "brouillons"
    | "selection"
    | "historique"
    | "resolution"
    | "plan"
    | "configurer"
    | "suivi";
  personne?: string;
  parcours?: string;
  jour?: string;
  curseur?: string;
  donnees?: {
    operation?: string;
    personnes?: { id: string; version: number }[];
  };
};

export async function handler(event: RoutePayload<Commande>) {
  const access = recordAccess(event.userWorkspaceId);
  if (!access) return new Response({}, { status: 403 });
  const base = process.env.ENRICH_ADMISSION_URL;
  const secret = process.env.ENRICH_SERVICE_SECRET;
  if (!base || !secret) return new Response({}, { status: 503 });
  const body = event.body;
  if (!body) return new Response({}, { status: 422 });
  const { route, personne, parcours, donnees } = body;
  let ids: string[] = [];
  let method = "GET";
  let path: string;
  const query = new URLSearchParams();
  switch (route) {
    case "brouillons":
      method = "POST";
      path = "brouillons";
      try {
        let cursor: string | undefined;
        do {
          const page: {
            data: { people: { id: string }[] };
            pageInfo: { hasNextPage: boolean; endCursor: string };
          } = await access.client.get("/rest/people", {
            query: { limit: 60, depth: 0, starting_after: cursor },
          });
          ids.push(...page.data.people.map((p) => p.id));
          if (
            page.pageInfo.hasNextPage &&
            (!page.pageInfo.endCursor || cursor === page.pageInfo.endCursor)
          )
            throw new Error("Pagination");
          cursor = page.pageInfo.hasNextPage
            ? page.pageInfo.endCursor
            : undefined;
        } while (cursor);
      } catch (error) {
        return failure(error);
      }
      break;
    case "selection":
      if (!Array.isArray(donnees?.personnes) || !donnees.personnes.length)
        return new Response({}, { status: 422 });
      ids = donnees.personnes.map((p) => p?.id);
      method = "POST";
      path = "selection";
      break;
    case "resolution":
    case "historique":
      ids = [personne ?? ""];
      if (route === "resolution") {
        if (!parcours || !/^[a-zA-Z0-9_-]+$/.test(parcours))
          return new Response({}, { status: 422 });
        method = "POST";
        path = `parcours/${parcours}/resolution`;
      } else {
        path = `personnes/${personne}/parcours`;
        if (parcours) query.set("parcours", parcours);
      }
      break;
    case "configurer":
    case "plan":
      method = route === "plan" ? "GET" : "PUT";
      path = "plan";
      break;
    case "suivi":
      path = "suivi";
      ids = donnees?.personnes?.map((p) => p.id) ?? [];
      query.set("jour", body.jour ?? "");
      if (body.curseur) query.set("curseur", body.curseur);
      break;
    default:
      return new Response({}, { status: 422 });
  }
  try {
    for (const id of route === "brouillons" ? [] : ids) {
      if (typeof id !== "string" || !uuid.test(id))
        return new Response({}, { status: 422 });
      const { data } = await access.client.get<{
        data: { person: { id: string } };
      }>(`/rest/people/${id}`);
      if (data.person.id !== id) return new Response({}, { status: 403 });
    }
  } catch (error) {
    return failure(error);
  }
  try {
    const url = new URL("/prospection/" + path, base);
    url.search = query.toString();
    const result = await fetch(url, {
      method,
      headers: {
        Authorization: "Bearer " + secret,
        "Content-Type": "application/json",
        "X-Workspace": access.workspace,
        "X-Member": access.account,
        "X-Personnes": ids.join(","),
      },
      body: method === "GET" ? undefined : JSON.stringify(donnees),
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    });
    if (route === "brouillons" && !result.ok)
      return new Response({}, { status: result.status });
    const payload = await result.json();
    if (route === "configurer" && result.ok) {
      const id = donnees?.operation;
      let projection = false;
      if (id && uuid.test(id)) {
        try {
          await access.client.post("/rest/prospectionPlans", {
            id,
            name: payload.expediteur || "Plan incomplet",
            configuration: payload,
          });
        } catch {
          /* La clé stable permet de vérifier une écriture sans accusé. */
        }
        try {
          const { data } = await access.client.get<{
            data: {
              prospectionPlan: {
                id: string;
                configuration: { version: number };
              };
            };
          }>("/rest/prospectionPlans/" + id);
          projection =
            data.prospectionPlan.id === id &&
            data.prospectionPlan.configuration.version === payload.version;
        } catch {
          projection = false;
        }
      }
      return new Response({ ...payload, projection });
    }
    if (route === "selection" && result.ok) {
      const lignes: Resultat[] = [];
      for (const r of payload.resultats as Resultat[]) {
        if (!ids.includes(r.id)) return new Response({}, { status: 403 });
        lignes.push(await projeter(access.client, r));
      }
      return new Response({ resultats: lignes });
    }
    return new Response(payload, { status: result.status });
  } catch (error) {
    const timeout = error instanceof Error && error.name === "TimeoutError";
    return new Response({}, { status: timeout ? 504 : 503 });
  }
}

export default defineLogicFunction({
  universalIdentifier: "8d859753-9b40-4c4d-a51f-70ea68a69fcc",
  name: "prospectionAccess",
  httpRouteTriggerSettings: {
    path: "/prospection",
    httpMethod: "POST",
    isAuthRequired: true,
  },
  handler,
});
