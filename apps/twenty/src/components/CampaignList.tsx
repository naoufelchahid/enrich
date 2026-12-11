import { useEffect, useRef, useState } from "react";
import { defineFrontComponent } from "twenty-sdk/define";
import {
  openSidePanelPage,
  SidePanelPages,
  useFrontComponentId,
  useRecordId,
} from "twenty-sdk/front-component";
import { CampaignRecord } from "./CampaignDetailView";
import { CampaignForm } from "./CampaignForm";
import {
  crm,
  launch,
  openRecord,
  prepareSubmission,
  states,
  waitingReason,
  type Campaign,
} from "./campaign-client";

export const LIST_COMPONENT = "2604572a-5f82-4350-9159-b04ca8ac87ff";

function CampaignList() {
  const selectedId = useRecordId();
  return selectedId ? <CampaignRecord /> : <CampaignHistory />;
}

function CampaignHistory() {
  const componentId = useFrontComponentId();
  const [rows, setRows] = useState<Campaign[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [editing, setEditing] = useState(false);
  const id = useRef("");
  useEffect(() => {
    let alive = true;
    if (editing) return;
    setLoading(true);
    async function load() {
      try {
        const items: Campaign[] = [];
        let cursor: string | undefined;
        do {
          const page: {
            data: { sectorCampaigns: Campaign[] };
            pageInfo: { hasNextPage: boolean; endCursor: string };
          } = await crm.get("/rest/sectorCampaigns", {
            query: { limit: 60, starting_after: cursor },
          });
          items.push(...page.data.sectorCampaigns);
          if (
            page.pageInfo.hasNextPage &&
            (!page.pageInfo.endCursor || page.pageInfo.endCursor === cursor)
          )
            throw new Error("Pagination invalide");
          cursor = page.pageInfo.hasNextPage
            ? page.pageInfo.endCursor
            : undefined;
        } while (alive && cursor);
        if (alive) {
          setRows(
            items.sort((a, b) =>
              (b.createdAt ?? "").localeCompare(a.createdAt ?? ""),
            ),
          );
          setError("");
        }
      } catch {
        if (alive) {
          setRows([]);
          setError("Historique indisponible.");
        }
      } finally {
        if (alive) setLoading(false);
      }
    }
    void load();
    return () => {
      alive = false;
    };
  }, [editing, refresh]);
  if (editing)
    return (
      <section>
        <h1>Nouvelle campagne</h1>
        <CampaignForm
          submit={async (criteria) => {
            if (!id.current) id.current = await prepareSubmission();
            const result = await launch(id.current, criteria, true);
            if (
              result.code === "admission_refused" ||
              result.code === "admission_unknown"
            ) {
              await openSidePanelPage({
                page: SidePanelPages.ViewFrontComponent,
                frontComponentId: componentId,
                recordId: result.campaign_id,
                objectNameSingular: "sectorCampaign",
                pageTitle:
                  result.code === "admission_refused"
                    ? "Échec au lancement"
                    : "Admission à confirmer",
              });
              setEditing(false);
            } else {
              await openRecord(result.campaign_id);
            }
          }}
        />
        <button onClick={() => setEditing(false)}>Retour à l’historique</button>
      </section>
    );
  return (
    <section>
      <h1>Recherche par secteur</h1>
      <button
        onClick={() => {
          id.current = "";
          setEditing(true);
        }}
      >
        Nouvelle campagne
      </button>
      <button disabled={loading} onClick={() => setRefresh((n) => n + 1)}>
        Actualiser
      </button>
      {error && <p role="alert">{error}</p>}
      {loading ? (
        <p role="status">Chargement…</p>
      ) : (
        !error && !rows.length && <p>Aucune campagne.</p>
      )}
      <ul>
        {rows.map((row) => (
          <li key={row.id}>
            <button
              onClick={() =>
                void openSidePanelPage({
                  page: SidePanelPages.ViewFrontComponent,
                  frontComponentId: componentId,
                  recordId: row.id,
                  objectNameSingular: "sectorCampaign",
                  pageTitle: row.name,
                })
              }
            >
              {row.name}
            </button>
            {row.createdAt && (
              <time dateTime={row.createdAt}>
                {" "}
                · {new Date(row.createdAt).toLocaleString("fr-FR")}
              </time>
            )}
            {" · "}
            {row.failureReason === "launch"
              ? "Échec au lancement"
              : (states[row.campaignState ?? ""] ?? "Admission à confirmer")}
            {row.campaignState === "queued" &&
              row.failureReason &&
              " · " + waitingReason(row.failureReason)}
          </li>
        ))}
      </ul>
    </section>
  );
}

export default defineFrontComponent({
  universalIdentifier: LIST_COMPONENT,
  name: "Historique des campagnes",
  component: CampaignList,
});
