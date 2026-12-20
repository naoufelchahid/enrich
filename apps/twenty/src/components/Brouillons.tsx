import "./daisy.css";
import "./controls.css";
import { useState, useEffect } from "react";
import { crm } from "./campaign-client";

import { MultipleChoice } from "./CampaignMultipleChoice";
import "./campaign-form.css";
import "./campaign-layout.css";

type Ligne = {
  id: string;
  nom: string;
  campagne: string;
  societe: string;
  poste: string;
  origine: string;
  motif: string;
  examen?: { objet: string; corps: string; motifs: string[][] };
  date?: string;
  ecart?: number;
};
const approches = {
  transformation: {
    label: "Transformationnelle",
    detail: "Nouvelles possibilités, différenciation et rendement collectif de l’IA.",
  },
  operationnelle: {
    label: "Opérationnelle",
    detail: "Maîtrise des charges ou croissance commerciale selon la fonction.",
  },
} as const;
type Approche = keyof typeof approches;
type Reglages = {
  approche?: Approche | null;
  campagnes: string[];
  choix: string[];
  debut: string;
  fin: string;
  jours: number[];
  plafond: number;
  minutes: number;
};
type Etat = {
  version: number;
  actif: boolean;
  verrou: boolean;
  options: Reglages;
  lignes: Ligne[];
  prochain: string;
  incident: string;
};
const jours = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"];
function basculer<T>(a: T[], b: T) {
  return a.includes(b) ? a.filter((x) => x !== b) : [...a, b];
}
const erreurs: Record<number, string> = {
  401: "Session invalide. Reconnectez-vous à Twenty.",
  403: "Accès refusé. Vérifiez le compte et les droits dans Twenty.",
  409: "Plan ou sélection en conflit. Actualisez et vérifiez les contacts éligibles.",
  422: "Paramètres refusés. Vérifiez l’approche, les jours, les horaires et les limites.",
  429: "Trop de requêtes. Patientez avant d’actualiser.",
  502: "Réponse du service invalide.",
  503: "Service de prospection ou CRM indisponible.",
  504: "Délai de réponse dépassé.",
};
const operations: Record<string, string> = {
  lire: "Actualisation",
  sauver: "Enregistrement",
  demarrer: "Lancement",
  pause: "Pause",
};

export function Pilotage({ id }: { id?: string }) {
  const [etat, setEtat] = useState<Etat>(),
    [options, setOptions] = useState<Reglages>(),
    [busy, setBusy] = useState(false),
    [erreur, setErreur] = useState(""),
    [incertain, setIncertain] = useState(false),
    [info, setInfo] = useState(""),
    [confirmation, confirmer] = useState(false);
  async function action(mode: string) {
    setBusy(true);
    setErreur("");
    setInfo("");
    confirmer(false);
    try {
      const res = await crm.post<Etat>("/s/prospection", {
        route: "brouillons",
        donnees:
          mode === "lire"
            ? { mode }
            : { mode, version: etat?.version, options },
      });
      if (
        !res?.options ||
        !Array.isArray(res.lignes) ||
        typeof res.actif !== "boolean"
      )
        throw new Error("Réponse invalide");
      setIncertain(false);
      setEtat(res);
      setOptions(res.options);
      if (mode === "sauver")
        setInfo("Configuration enregistrée. Le dépôt reste arrêté.");
    } catch (error) {
      const status = (error as { status?: number } | null)?.status;
      const doute =
        mode !== "lire" && (!status || status >= 500 || status === 408);
      if (doute) setIncertain(true);
      const code = status ? `HTTP ${status}` : "sans réponse exploitable";
      const motif = status
        ? (erreurs[status] ?? "Erreur de communication avec Twenty.")
        : "Vérifiez la connexion à Twenty.";
      setErreur(
        `${operations[mode]} (${code}) · ${motif}` +
          (doute
            ? " Actualisez pour vérifier le résultat avant toute nouvelle action."
            : ""),
      );
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    void action("lire");
  }, []);
  useEffect(() => {
    if ((etat?.actif || etat?.verrou) && !busy) {
      const t = setTimeout(() => void action("lire"), 60000);
      return () => clearTimeout(t);
    }
  }, [etat, busy]);
  const groupes = new Map(etat?.lignes.map((l) => [l.origine, l.campagne]));
  const noms = new Map(
    [...groupes].map(([cle, nom]) => [
      [...groupes.values()].filter((x) => x === nom).length > 1
        ? nom + " · " + cle
        : nom,
      cle,
    ]),
  );
  const visibles =
    etat?.lignes.filter((l) =>
      id ? l.id === id : options?.campagnes.includes(l.origine),
    ) ?? [];
  const prets = visibles.filter(
    (l) => !l.motif && options?.choix.includes(l.id),
  );
  const faits = etat?.lignes.filter((x) => x.date) ?? [];
  function regler(delta: Partial<Reglages>) {
    if (options) setOptions({ ...options, ...delta });
    confirmer(false);
    setInfo("");
  }
  return (
    <main className="prospect-drafts">
      <div className="draft-heading">
        <h2>Prospection</h2>
        <button
          className="ev-btn"
          disabled={busy}
          onClick={() => void action("lire")}
        >
          Actualiser
        </button>
      </div>
      <div className="draft-notice">
        <strong>
          Brouillons uniquement ·{" "}
          {incertain || !etat
            ? "État à vérifier"
            : etat.verrou
              ? "Vérification du dépôt"
              : etat?.actif
                ? "En cours"
                : "À l’arrêt"}
        </strong>
        <br />
        Thunderbird · n.chahid@contextelab.ma · Champ À vide
        <br />
        Aucun envoi, aucune invitation LinkedIn. Les brouillons sont rédigés
        après le lancement.
      </div>
      {busy && (
        <p role="status">
          <span aria-hidden="true" className="ev-loading ev-loading-spinner" />
          Chargement…
        </p>
      )}
      {erreur && (
        <p className="ev-alert ev-alert-error ev-alert-soft" role="alert">
          {erreur}
        </p>
      )}
      {info && <p role="status">{info}</p>}
      {etat && options && (
        <>
          <div className={id ? "draft-person" : "draft-settings"}>
            <div className="draft-selection">
              {!id && (
                <fieldset
                  disabled={busy || etat.verrou || etat.actif}
                  className="draft-picker"
                >
                  <div className="campaign-form">
                    {noms.size ? (
                      <MultipleChoice
                        field="prospection_campaigns"
                        label="Campagnes"
                        options={[...noms.keys()]}
                        selected={[...noms]
                          .filter(([, cle]) => options.campagnes.includes(cle))
                          .map(([nom]) => nom)}
                        toggle={(nom) => {
                          const campagnes = basculer(
                            options.campagnes,
                            noms.get(nom)!,
                          );
                          regler({
                            campagnes,
                            choix: options.choix.filter((i) =>
                              etat.lignes.some(
                                (l) =>
                                  l.id === i && campagnes.includes(l.origine),
                              ),
                            ),
                          });
                        }}
                      />
                    ) : (
                      <span>
                        Aucune campagne terminée avec des contacts accessibles.
                      </span>
                    )}
                  </div>
                </fieldset>
              )}
              {!id && (
                <fieldset className="draft-approach" disabled={busy || etat.verrou || etat.actif}>
                  <legend>Approche pour tous les contacts</legend>
                  {etat.actif && !options.approche ? (
                    <span>Opération en cours avec le choix automatique initial.</span>
                  ) : (
                    <div>
                      {(Object.keys(approches) as Approche[]).map((approche) => (
                        <label key={approche} className={options.approche === approche ? "chosen" : ""}>
                          <input
                            type="radio"
                            name="approche"
                            value={approche}
                            checked={options.approche === approche}
                            onChange={() => regler({ approche })}
                          />
                          <span>
                            <strong>{approches[approche].label}</strong>
                            <small>{approches[approche].detail}</small>
                          </span>
                        </label>
                      ))}
                    </div>
                  )}
                  {!etat.actif && !options.approche && (
                    <small>Choisissez une approche avant de lancer la campagne.</small>
                  )}
                </fieldset>
              )}
              <div className="draft-progress">
                <strong>{faits.length} déposés</strong>
                <span>{prets.length} sélectionnés en attente</span>
                {etat.prochain && (
                  <span>Prochain dépôt au plus tôt le {etat.prochain}</span>
                )}
                {(etat.actif || etat.verrou) && (
                  <button
                    className="ev-btn ev-btn-primary"
                    disabled={busy}
                    onClick={() => void action("pause")}
                  >
                    Mettre en pause
                  </button>
                )}
              </div>
              {etat.incident && (
                <p
                  className="ev-alert ev-alert-error ev-alert-soft"
                  role="alert"
                >
                  {etat.incident}
                </p>
              )}
            </div>
            {!id && (
              <fieldset
                className="draft-schedule"
                disabled={busy || etat.verrou || etat.actif}
              >
                <legend>Rythme · Africa/Casablanca</legend>
                <div className="draft-days">
                  {jours.map((j, i) => (
                    <label key={j}>
                      <input
                        className="ev-checkbox ev-checkbox-primary"
                        type="checkbox"
                        checked={options.jours.includes(i + 1)}
                        onChange={() =>
                          regler({ jours: basculer(options.jours, i + 1) })
                        }
                      />
                      {j}
                    </label>
                  ))}
                </div>
                <div className="draft-hours">
                  <label>
                    De{" "}
                    <input
                      className="ev-input"
                      type="time"
                      value={options.debut}
                      onChange={(e) => regler({ debut: e.target.value })}
                    />
                  </label>
                  <label>
                    à{" "}
                    <input
                      className="ev-input"
                      type="time"
                      value={options.fin}
                      onChange={(e) => regler({ fin: e.target.value })}
                    />
                  </label>
                  <label>
                    Intervalle (min){" "}
                    <input
                      className="ev-input"
                      type="number"
                      min={1}
                      max={1440}
                      value={options.minutes}
                      onChange={(e) =>
                        regler({ minutes: Number(e.target.value) })
                      }
                    />
                  </label>
                  <label>
                    Maximum par jour{" "}
                    <input
                      className="ev-input"
                      type="number"
                      min={1}
                      max={1000}
                      value={options.plafond}
                      onChange={(e) =>
                        regler({ plafond: Number(e.target.value) })
                      }
                    />
                  </label>
                </div>
                <small>
                  Traitement individuel dans la plage choisie. L’intervalle
                  minimum entre deux dossiers tient compte de la fin du
                  précédent.
                </small>
              </fieldset>
            )}
          </div>
          {!id && visibles.length > 0 && (
            <div className="draft-actions">
              <button
                className="ev-btn"
                disabled={etat.actif || etat.verrou || busy}
                onClick={() =>
                  regler({
                    choix: visibles.filter((x) => !x.motif).map((x) => x.id),
                  })
                }
              >
                Tout sélectionner
              </button>
              <button
                className="ev-btn"
                disabled={etat.actif || etat.verrou || busy}
                onClick={() => regler({ choix: [] })}
              >
                Tout décocher
              </button>
              <button
                className="ev-btn draft-save"
                disabled={incertain || etat.actif || etat.verrou || busy}
                onClick={() => void action("sauver")}
              >
                Enregistrer sans lancer
              </button>
              {!incertain &&
                !etat.verrou &&
                !etat.actif &&
                prets.length > 0 &&
                (confirmation && options.approche ? (
                  <>
                    <button
                      disabled={busy}
                      className="ev-btn ev-btn-primary"
                      onClick={() => void action("demarrer")}
                    >
                      Confirmer le dépôt de {prets.length} brouillon(s) · {approches[options.approche].label}
                    </button>
                    <button className="ev-btn" onClick={() => confirmer(false)}>
                      Annuler
                    </button>
                  </>
                ) : (
                  <button
                    className="ev-btn ev-btn-primary"
                    disabled={busy || !options.approche}
                    onClick={() => confirmer(true)}
                  >
                    Lancer la campagne
                  </button>
                ))}
            </div>
          )}
          {visibles.length > 0 && (
            <div className="draft-contacts">
              <table
                className="ev-table"
                style={{
                  width: "100%",
                  textAlign: "left",
                  borderCollapse: "collapse",
                }}
              >
                <thead>
                  <tr>
                    {!id && <th>Inclure</th>}
                    <th>Nom du contact</th>
                    <th>Titre</th>
                    <th>Entreprise</th>
                  </tr>
                </thead>
                <tbody>
                  {visibles.map((l) => (
                    <tr key={l.id} style={{ borderTop: "1px solid #8996a535" }}>
                      {!id && (
                        <td
                          style={{ padding: "10px 0" }}
                          title={l.motif || "Inclure dans la campagne"}
                        >
                          <input
                            className="ev-checkbox ev-checkbox-primary"
                            type="checkbox"
                            aria-label={"Inclure " + l.nom}
                            checked={options.choix.includes(l.id)}
                            disabled={
                              busy || etat.actif || etat.verrou || !!l.motif
                            }
                            onChange={() =>
                              regler({ choix: basculer(options.choix, l.id) })
                            }
                          />
                        </td>
                      )}
                      <td>{l.nom}</td>
                      <td>{l.poste || "—"}</td>
                      <td>{l.societe || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {visibles.some((l) => l.motif || l.date) && (
                <details>
                  <summary>Suivi et exclusions</summary>
                  {visibles
                    .filter((l) => l.motif || l.date)
                    .map((l) => (
                      <div key={l.id}>
                        {l.nom} · {l.motif} {l.date}{" "}
                        {l.ecart ? " · " + l.ecart + " s" : ""}
                        {l.examen && (
                          <details>
                            <summary>
                              Relire la dernière version et les motifs
                            </summary>
                            <strong>{l.examen.objet}</strong>
                            <p style={{ whiteSpace: "pre-wrap" }}>
                              {l.examen.corps}
                            </p>
                            {l.examen.motifs.map((motifs, index) => (
                              <p key={index}>
                                <strong>Version {index + 1}</strong> ·{" "}
                                {motifs.join(" ")}
                              </p>
                            ))}
                          </details>
                        )}
                      </div>
                    ))}
                </details>
              )}
            </div>
          )}
        </>
      )}
    </main>
  );
}
