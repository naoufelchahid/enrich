import "./daisy.css";
import "./controls.css";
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
import "./campaign-layout.css";
import { CampaignForm } from "./CampaignForm";
import {
  crm,
  createSubmission,
  openRecord,
  campaignReason,
  campaignStatus,
  type Campaign,
} from "./campaign-client";

export const LIST_COMPONENT = "2604572a-5f82-4350-9159-b04ca8ac87ff";

function CampaignList() {
  const selectedId = useRecordId();
  return selectedId ? (
    <CampaignRecord key={selectedId} panel />
  ) : (
    <CampaignHistory />
  );
}

function CampaignHistory() {
  const componentId = useFrontComponentId();
  const [rows, setRows] = useState<Campaign[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [editing, setEditing] = useState(false);
  const submission = useRef<ReturnType<typeof createSubmission>>(undefined);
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
      <CampaignForm
        onBack={() => setEditing(false)}
        submit={async (criteria) => {
          const result = await submission.current!(criteria);
          if (result.state) {
            await openRecord(result.campaign_id);
            setEditing(false);
          }
          return result;
        }}
      />
    );
  return (
    <section className="campaign-history">
      <header className="campaign-history-heading">
        <h1 id="campaign-history-title">Campagnes sectorielles</h1>
        <div className="campaign-history-actions">
          {!loading && !error && (
            <span className="campaign-count">
              {rows.length} campagne{rows.length > 1 ? "s" : ""}
            </span>
          )}
          <button
            className="ev-btn ev-btn-primary"
            onClick={() => {
              submission.current = createSubmission();
              setEditing(true);
            }}
          >
            Nouvelle campagne
          </button>
          <button
            className="ev-btn"
            disabled={loading}
            onClick={() => setRefresh((n) => n + 1)}
          >
            Actualiser
          </button>
        </div>
      </header>
      {error && (
        <p className="ev-alert ev-alert-error ev-alert-soft" role="alert">
          {error}
        </p>
      )}
      {loading ? (
        <p role="status">
          <span aria-hidden="true" className="ev-loading ev-loading-spinner" />
          Chargement…
        </p>
      ) : (
        !error && !rows.length && <p>Aucune campagne.</p>
      )}
      {rows.length > 0 && (
        <div className="campaign-history-scroll">
          <table className="ev-table" aria-labelledby="campaign-history-title">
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
                      className="ev-btn ev-btn-ghost campaign-name"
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
                      className="ev-badge campaign-status"
                      data-state={
                        row.failureReason === "launch"
                          ? "failed"
                          : row.campaignState
                      }
                    >
                      {campaignStatus(row)}
                    </span>
                  </td>
                  <td>
                    {row.createdAt && (
                      <time dateTime={row.createdAt}>
                        <span>
                          {new Date(row.createdAt).toLocaleDateString("fr-FR")}
                        </span>{" "}
                        <small>
                          {new Date(row.createdAt).toLocaleTimeString("fr-FR")}
                        </small>
                      </time>
                    )}
                  </td>
                  <td>{campaignReason(row)}</td>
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
