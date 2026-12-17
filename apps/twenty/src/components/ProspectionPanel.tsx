import { useState, useEffect, type ComponentProps } from "react";

import { crm } from "./campaign-client";
import {
  ancienne,
  commande,
  type Personne,
  type Ligne,
  type Resultat,
} from "../logic/prospection-selection";
import { ProspectionDetail } from "./ProspectionDetail";
import { resolution } from "../logic/prospection";

type Plan = {
  version: number;
  expediteur: string;
  jours: number[];
  plafond: number;
  fuseau: string;
  plages: { debut: string; fin: string }[];
  actif: boolean;
  manquants: string[];
};
type Tableau = {
  jour: string;
  solde: number;
  prets: number;
  actifs: number;
  acceptes: number;
  suspensions: number;
  incidents: number;
  personnes: Ligne[];
  curseur: string | null;
};
type Detail = ComponentProps<typeof ProspectionDetail> & {
  id: string;
  revision: number;
  etape: string;
};
const jours = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"];
const appel = <T,>(route: string, params: object = {}) =>
  crm.post<T>("/s/prospection", { route, ...params });
export function Liste({
  lignes,
  choix,
  changer,
  ouvrir,
}: {
  lignes: Ligne[];
  choix: string[];
  changer: (ids: string[]) => void;
  ouvrir: (id: string) => void;
}) {
  return (
    <ul style={{ padding: 0, listStyle: "none" }}>
      {lignes.map((p) => (
        <li
          key={p.id}
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            borderBottom: "1px solid #ddd",
            padding: "12px 0",
          }}
        >
          <label style={{ flex: 1 }}>
            <input
              type="checkbox"
              checked={choix.includes(p.id)}
              onChange={(e) =>
                changer(
                  e.target.checked
                    ? [...choix, p.id]
                    : choix.filter((id) => id !== p.id),
                )
              }
            />{" "}
            {p.nom || p.id}
          </label>
          <span>
            {p.statut}
            {p.motif && <small style={{ display: "block" }}>{p.motif}</small>}
          </span>
          <button onClick={() => ouvrir(p.id)}>Détail</button>
        </li>
      ))}
    </ul>
  );
}
function Configuration({
  plan,
  sauver,
}: {
  plan: Plan;
  sauver: (p: Plan) => void;
}) {
  const [p, set] = useState(plan);
  return (
    <details open={!plan.actif}>
      <summary>
        Plan d’envoi · {plan.actif ? p.expediteur : "Envoi désactivé"}
      </summary>
      <form
        style={{ display: "grid", gap: 12, padding: "16px 0" }}
        onSubmit={(e) => {
          e.preventDefault();
          sauver(p);
        }}
      >
        <label>
          Expéditeur{" "}
          <input
            value={p.expediteur}
            onChange={(e) => set({ ...p, expediteur: e.target.value })}
          />
        </label>
        <label>
          Fuseau horaire{" "}
          <input
            placeholder="Africa/Casablanca"
            value={p.fuseau}
            onChange={(e) => set({ ...p, fuseau: e.target.value })}
          />
        </label>
        <label>
          Plafond quotidien{" "}
          <input
            type="number"
            min="0"
            value={p.plafond}
            onChange={(e) => set({ ...p, plafond: Number(e.target.value) })}
          />
        </label>
        <div>
          {jours.map((j, i) => (
            <label key={j}>
              <input
                type="checkbox"
                checked={p.jours.includes(i + 1)}
                onChange={(e) =>
                  set({
                    ...p,
                    jours: e.target.checked
                      ? [...p.jours, i + 1]
                      : p.jours.filter((n) => n !== i + 1),
                  })
                }
              />
              {j}{" "}
            </label>
          ))}
        </div>
        {p.plages.map((plage, i) => (
          <div key={i}>
            {(["debut", "fin"] as const).map((k) => (
              <label key={k}>
                {k === "debut" ? "De " : " à "}
                <input
                  type="time"
                  required
                  value={plage[k]}
                  onChange={(e) =>
                    set({
                      ...p,
                      plages: p.plages.map((v, n) =>
                        n === i ? { ...v, [k]: e.target.value } : v,
                      ),
                    })
                  }
                />
              </label>
            ))}{" "}
            <button
              type="button"
              onClick={() =>
                set({ ...p, plages: p.plages.filter((_, n) => n !== i) })
              }
            >
              Supprimer
            </button>
          </div>
        ))}
        <div>
          <button
            type="button"
            onClick={() =>
              set({
                ...p,
                plages: [...p.plages, { debut: "09:00", fin: "12:00" }],
              })
            }
          >
            Ajouter une plage
          </button>{" "}
          <button type="submit">Enregistrer le plan</button>
        </div>
        <small>
          Une configuration incomplète ou un plafond nul empêche tout départ.
        </small>
      </form>
    </details>
  );
}

export function Pilotage({ id }: { id?: string }) {
  const [plan, setPlan] = useState<Plan>(),
    [tableau, setTableau] = useState<Tableau>(),
    [rows, setRows] = useState<Ligne[]>([]),
    [ids, setIds] = useState<string[]>([]),
    [details, setDetails] = useState<Detail[]>(),
    [personne, setPersonne] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false),
    [cursor, setCursor] = useState<string>(),
    [page, setPage] = useState<string>(),
    [version, setVersion] = useState("");
  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setMessage("");
    try {
      await fn();
    } catch {
      setMessage(
        "Opération non confirmée. Actualisez les données et vérifiez les valeurs saisies.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function ouvrir(personne: string) {
    setDetails(undefined);
    setPersonne(personne);
    setDetails(await appel<Detail[]>("historique", { personne }));
  }
  async function charger(c?: string) {
    const p = await appel<Plan>("plan");
    setPlan(p);
    let lignes: Ligne[] = [];
    if (id) {
      const reponse = await crm.get<{ data: { person: Personne } }>(
        "/rest/people/" + id,
      );
      lignes = [ancienne(reponse.data.person)];
      setIds([id]);
      await ouvrir(id);
    } else {
      const result = await crm.get<{
        data: { people: Personne[] };
        pageInfo: { hasNextPage: boolean; endCursor: string };
      }>("/rest/people", { query: { limit: 50, starting_after: c } });
      lignes = result.data.people.map(ancienne);
      setCursor(
        result.pageInfo.hasNextPage ? result.pageInfo.endCursor : undefined,
      );
      setPage(c);
      setIds([]);
    }
    const t = await appel<Tableau>("suivi", {
      donnees: {
        personnes: lignes.map(({ id, version }) => ({ id, version })),
      },
    });
    setTableau(t);
    setRows(
      lignes.map((l) => ({ ...l, ...t.personnes.find((r) => r.id === l.id) })),
    );
  }
  useEffect(() => {
    void run(() => charger());
  }, [id]);
  function agir(action: "selectionner" | "retirer") {
    const donnees = commande(
      rows.filter((p) => ids.includes(p.id)),
      action,
      crypto.randomUUID(),
    );
    void run(async () => {
      const r = await appel<{ resultats: Resultat[] }>("selection", {
        donnees,
      });
      setMessage(
        r.resultats
          .map(
            (x) =>
              (rows.find((y) => y.id === x.id)?.nom ?? x.id) +
              " · " +
              (x.motif || x.statut),
          )
          .join(" / "),
      );
      await charger(page);
    });
  }
  return (
    <section
      style={{
        padding: 20,
        maxWidth: 900,
        margin: "auto",
        fontFamily: "inherit",
        lineHeight: 1.5,
      }}
    >
      <h2>Prospection</h2>
      {message && <p role="status">{message}</p>}
      <fieldset disabled={busy} style={{ border: 0, padding: 0, minWidth: 0 }}>
        {!id && plan && (
          <Configuration
            key={plan.version}
            plan={plan}
            sauver={({ version, expediteur, fuseau, jours, plages, plafond }) =>
              void run(async () => {
                const sauvegarde = await appel<{ projection: boolean }>(
                  "configurer",
                  {
                    donnees: {
                      operation: crypto.randomUUID(),
                      version,
                      expediteur,
                      fuseau,
                      jours,
                      plages,
                      plafond,
                    },
                  },
                );
                await charger(page);
                setMessage(
                  sauvegarde.projection
                    ? "Plan enregistré"
                    : "Plan enregistré dans Enrich. Copie Twenty non confirmée.",
                );
              })
            }
          />
        )}
        {tableau && (
          <>
            <h3>
              {tableau.solde} places disponibles · {tableau.jour}
            </h3>
            <p>
              Sur cette page · {tableau.prets} prêts · {tableau.actifs} en
              traitement · {tableau.acceptes} acceptés · {tableau.suspensions} à
              examiner · {tableau.incidents} incidents
            </p>
          </>
        )}
        <button disabled={!ids.length} onClick={() => agir("selectionner")}>
          Prêt à envoyer ({ids.length})
        </button>{" "}
        <button disabled={!ids.length} onClick={() => agir("retirer")}>
          Retirer la sélection
        </button>{" "}
        <button onClick={() => void run(() => charger(page))}>
          Actualiser
        </button>
        <Liste
          lignes={rows}
          choix={ids}
          changer={setIds}
          ouvrir={(s) => void run(() => ouvrir(s))}
        />
        {page && (
          <button onClick={() => void run(() => charger())}>
            Première page
          </button>
        )}
        {cursor && (
          <button onClick={() => void run(() => charger(cursor))}>
            Page suivante
          </button>
        )}
        {details?.length === 0 && <p>Aucun parcours pour cette personne.</p>}
        {details?.map((d) => (
          <div key={d.id}>
            <ProspectionDetail {...d} />
            {d.motif === "Profil retiré" && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void run(async () => {
                    await appel("resolution", {
                      personne,
                      parcours: d.id,
                      donnees: resolution(
                        d.etape,
                        d.revision,
                        crypto.randomUUID(),
                        "Profil choisi " + version,
                        version,
                      ),
                    });
                    await ouvrir(personne);
                  });
                }}
              >
                <label>
                  Version de remplacement{" "}
                  <input
                    required
                    value={version}
                    onChange={(e) => setVersion(e.target.value)}
                  />
                </label>
                <button>Recontrôler la cible</button>
              </form>
            )}
          </div>
        ))}
      </fieldset>
      {busy && <p role="status">Chargement…</p>}
    </section>
  );
}
