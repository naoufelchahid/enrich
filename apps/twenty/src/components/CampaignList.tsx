import { useEffect, useRef, useState } from "react";
import { defineFrontComponent } from "twenty-sdk/define";
import {
  openSidePanelPage,
  SidePanelPages,
  useFrontComponentId,
  useRecordId,
} from "twenty-sdk/front-component";
import { CampaignRecord } from "./CampaignDetailView";
import "./campaign-results.css";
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
    <section className="campaign-history">
      <h1 id="campaign-history-title">Campagnes sectorielles</h1>
      <div className="campaign-history-actions">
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
      </div>
      {error && <p role="alert">{error}</p>}
      {loading ? (
        <p role="status">Chargement…</p>
      ) : (
        !error && !rows.length && <p>Aucune campagne.</p>
      )}
      {rows.length > 0 && (
        <div className="campaign-history-scroll">
          <table aria-labelledby="campaign-history-title">
            <thead>
              <tr>
                <th scope="col">Campagne</th>
                <th scope="col">Statut</th>
                <th scope="col">Date de création</th>
                <th scope="col">Remarques</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td>
                    <button
                      className="campaign-status campaign-name"
                      id={"sector-campaign-" + row.id}
                      data-twenty-panel-origin="true"
                      onClick={() => {
                        void openSidePanelPage({
                          page: SidePanelPages.ViewFrontComponent,
                          frontComponentId: componentId,
                          recordId: row.id,
                          objectNameSingular: "sectorCampaign",
                          pageTitle: row.name,
                          resetNavigationStack: true,
                        });
                      }}
                    >
                      {row.name}
                    </button>
                  </td>
                  <td>
                    <span
                      className="campaign-status"
                      data-state={
                        row.failureReason === "launch"
                          ? "failed"
                          : row.campaignState
                      }
                    >
                      {row.failureReason === "launch"
                        ? "Échec au lancement"
                        : (states[row.campaignState ?? ""] ?? "Admission à confirmer")}
                    </span>
                  </td>
                  <td>
                    {row.createdAt && (
                      <time dateTime={row.createdAt}>
                        {new Date(row.createdAt).toLocaleString("fr-FR")}
                      </time>
                    )}
                  </td>
                  <td>{row.failureReason && row.failureReason !== "launch" && waitingReason(row.failureReason)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default defineFrontComponent({
  universalIdentifier: LIST_COMPONENT,
  name: "Historique des campagnes",
  component: CampaignList,
});
