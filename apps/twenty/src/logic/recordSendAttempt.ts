import { randomUUID } from "node:crypto";
import { defineLogicFunction } from "twenty-sdk/define";
import { Response, type RoutePayload } from "twenty-sdk/logic-function";
import { failure, recordAccess, uuid } from "./record-access";

type Attempt = { id: string; date: string; result: "SENT" | "FAILED" };
type Person = {
  id: string;
  sectorAttemptVersion: number | null;
  sectorAttempts: Attempt[] | null;
};
type Request = { person: string; attempt?: Attempt; action?: "prepare" };

export async function handler(event: RoutePayload<Request>) {
  const access = recordAccess(event.userWorkspaceId);
  if (!access) return new Response({}, { status: 403 });
  const { person, attempt } = event.body ?? {};
  if (!person || !uuid.test(person)) return new Response({}, { status: 422 });
  if (event.body?.action === "prepare") {
    try {
      const record = await access.client.get<{
        data: { person: { id: string } };
      }>(`/rest/people/${person}`);
      if (record.data.person.id !== person)
        return new Response({}, { status: 403 });
      return new Response({ id: randomUUID() });
    } catch (error) {
      return failure(error);
    }
  }
  if (
    !attempt ||
    !uuid.test(attempt.id) ||
    !["SENT", "FAILED"].includes(attempt.result) ||
    typeof attempt.date !== "string" ||
    !/(Z|[+-]\d\d:\d\d)$/.test(attempt.date) ||
    !Number.isFinite(Date.parse(attempt.date)) ||
    Date.parse(attempt.date) > Date.now()
  )
    return new Response({ code: "invalid_attempt" }, { status: 422 });
  const normalized: Attempt = {
    id: attempt.id,
    date: new Date(attempt.date).toISOString(),
    result: attempt.result,
  };
  try {
    for (let retry = 0; retry < 5; retry++) {
      const { data }: { data: { person: Person } } = await access.client.get<{
        data: { person: Person };
      }>(`/rest/people/${person}`);
      if (data.person.id !== person) return new Response({}, { status: 403 });
      const history = data.person.sectorAttempts ?? [];
      const saved = history.find((item) => item.id === normalized.id);
      if (saved)
        return new Response(
          {
            recorded:
              saved.date === normalized.date &&
              saved.result === normalized.result,
          },
          {
            status:
              saved.date === normalized.date &&
              saved.result === normalized.result
                ? 200
                : 409,
          },
        );
      const attempts = [...history, normalized].sort(
        (a, b) => a.date.localeCompare(b.date) || a.id.localeCompare(b.id),
      );
      const version = data.person.sectorAttemptVersion;
      const condition =
        version == null
          ? "sectorAttemptVersion[is]:NULL"
          : `sectorAttemptVersion[eq]:${version}`;
      const updated = await access.client.patch<{
        data: { updatePeople: { id: string }[] };
      }>(
        "/rest/people",
        {
          sectorAttempts: attempts,
          sectorAttemptVersion: (version ?? 0) + 1,
          sectorSendStatus: attempts[attempts.length - 1].result,
          sectorLastSuccess:
            attempts.filter((item) => item.result === "SENT").at(-1)?.date ??
            null,
        },
        { query: { filter: `and(id[eq]:${person},${condition})` } },
      );
      if (updated.data.updatePeople.some((row) => row.id === person))
        return new Response({ recorded: true });
    }
    return new Response({ code: "record_changed" }, { status: 409 });
  } catch (error) {
    return failure(error);
  }
}
export default defineLogicFunction({
  universalIdentifier: "68e96942-af79-4a63-9f28-bba45b9fdc23",
  name: "recordSectorSendAttempt",
  httpRouteTriggerSettings: {
    path: "/recherche-par-secteur/essai",
    httpMethod: "POST",
    isAuthRequired: true,
  },
  handler,
});
