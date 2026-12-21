import "./daisy.css";
import "./controls.css";
import { Fragment, useState, useEffect } from "react";
import { crm } from "./campaign-client";

import { MultipleChoice } from "./CampaignMultipleChoice";
import "./campaign-form.css";
import "./campaign-layout.css";

type Reprise = { cible: string; numero?: number };
type VersionRefusee = {
  objet: string;
  corps: string;
  erreurs: string[];
  decision: { combinaison: string; justification: string };
};
type Ligne = {
  reprogrammable?: boolean;
  approuvee?: number;
  id: string;
  nom: string;
  campagne: string;
  societe: string;
  entreprise?: string;
  effectif?: number | null;
  segment?: Segment | null;
  tailleAVerifier?: boolean;
  decision?: {
    axe: string;
    pattern: string;
    combinaison?: string;
    accroche?: string;
    offre?: string;
    justification: string;
  } | null;
  segmentTraite?: Segment | null;
  poste: string;
  origine: string;
  motif: string;
  examen?: {
    objet: string;
    corps: string;
    motifs: string[][];
    versions?: VersionRefusee[];
  };
  date?: string;
  ecart?: number;
};
const segments = {
  petite: {
    label: "Petite",
    taille: "1–49",
    detail: "Formation et mise en pratique de l’IA · Appel de 15 min",
  },
  moyenne: {
    label: "Moyenne",
    taille: "50–249",
    detail: "Maturité digitale · Audit sans engagement",
  },
  grande: {
    label: "Grande",
    taille: "250 et plus",
    detail: "Shadow IA et adoption collective · Audit sans engagement",
  },
} as const;
type Segment = keyof typeof segments;
const tailles = Object.keys(segments) as Segment[];
type Reglages = {
  approche?: string | null;
  segments?: Record<string, Segment>;
  campagnes: string[];
  choix: string[];
  debut: string;
  fin: string;
  jours: number[];
  plafond: number;
  minutes: number;
};
type Etat = {
  variantes?:
    | ({ etat: "active"; total: number } & Record<Segment, number>)
    | { etat: "absente" | "perimee" | "illisible" };
  depotsJour?: number;
  etape?: string | null;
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
  422: "Paramètres refusés. Vérifiez les segments, les jours, les horaires et les limites.",
  429: "Trop de requêtes. Patientez avant d’actualiser.",
  502: "Réponse du service invalide.",
  503: "Service de prospection ou CRM indisponible.",
  504: "Délai de réponse dépassé.",
};
const operations: Record<string, string> = {
  lire: "Actualisation",
  valider: "Approbation",
  reprogrammer: "Reprogrammation",
  sauver: "Enregistrement",
  demarrer: "Lancement",
  pause: "Pause",
};

const filtres = [
  "Tous",
  "Disponibles",
  "Sélectionnés",
  "Déposés",
  "À vérifier",
  "Exclus",
] as const;
type Filtre = (typeof filtres)[number];

function verifierRythme(o: Reglages) {
  if (!o.jours.length) return "Choisissez au moins un jour.";
  if (!o.debut || !o.fin || o.debut >= o.fin)
    return "Indiquez une fin après l’heure de début.";
  if (!Number.isInteger(o.minutes) || o.minutes < 1 || o.minutes > 1440)
    return "L’intervalle doit être compris entre 1 et 1 440 minutes entières.";
  if (!Number.isInteger(o.plafond) || o.plafond < 1 || o.plafond > 1000)
    return "Le maximum par jour doit être un entier de 1 à 1 000.";
  return "";
}
function resume(o: Reglages) {
  const actifs = jours.filter((_, i) => o.jours.includes(i + 1));
  const periode =
    actifs.length === 7
      ? "Tous les jours"
      : actifs.join() === jours.slice(0, 5).join()
        ? "Lun – Ven"
        : actifs.join(", ");
  return [
    periode,
    o.debut + " – " + o.fin,
    o.minutes + " min minimum",
    o.plafond + " max. / jour",
  ].join(" · ");
}
function duree(s: number) {
  const h = Math.floor(s / 3600);
  return [
    h ? h + " h" : "",
    Math.floor((s % 3600) / 60) + " min",
    (s % 60) + " s",
  ]
    .filter(Boolean)
    .join(" ");
}
function normaliser(t: string) {
  return t
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}
export function Pilotage({ id }: { id?: string }) {
  const [etat, setEtat] = useState<Etat>(),
    [options, setOptions] = useState<Reglages>(),
    [busy, setBusy] = useState(false),
    [erreur, setErreur] = useState(""),
    [incertain, setIncertain] = useState(false),
    [info, setInfo] = useState(""),
    [filtre, filtrer] = useState<Filtre>("Tous"),
    [recherche, chercher] = useState(""),
    [rythme, ouvrirRythme] = useState(false),
    [actualisation, demanderLecture] = useState(false),
    [retrait, demanderRetrait] = useState<string>(),
    [revue, ouvrirRevue] = useState<string>(),
    [confirmation, confirmer] = useState(false);
  async function action(mode: string, reprise?: Reprise) {
    demanderLecture(false);
    demanderRetrait(undefined);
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
            : reprise
              ? { mode, version: etat?.version, ...reprise }
              : {
                  mode,
                  version: etat?.version,
                  options:
                    mode === "pause"
                      ? options
                      : { ...options, approche: "segmentation" },
                },
      });
      if (
        !res?.options ||
        !Array.isArray(res.lignes) ||
        typeof res.actif !== "boolean"
      )
        throw new Error("Réponse invalide");
      setIncertain(false);
      setEtat(res);
      if (
        mode === "lire" &&
        incertain &&
        res.version === etat?.version &&
        !res.actif &&
        !res.verrou
      ) {
        setInfo(
          "Aucun changement enregistré sur le serveur. Vos réglages locaux sont conservés.",
        );
      } else {
        setOptions(res.options);
      }
      if (reprise) {
        ouvrirRevue(undefined);
        filtrer("Sélectionnés");
        chercher("");
        setInfo(
          (reprise.numero
            ? "Version " + reprise.numero + " approuvée. "
            : "Les contrôles seront repris. ") +
            (res.actif
              ? "Contact ajouté en fin de file au rythme prévu."
              : "Contact ajouté au plan. Le dépôt reste arrêté."),
        );
      }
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
      const t = setTimeout(() => void action("lire"), 20000);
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
  const selection = new Set(options?.choix);
  const disponibles = visibles.filter((l) => !l.motif && !l.date);
  const prets = disponibles.filter((l) => selection.has(l.id));
  const examen = (l: Ligne) =>
    !!l.examen ||
    l.tailleAVerifier ||
    l.motif?.startsWith("Examen humain") ||
    l.motif === "Dépôt à vérifier";
  const variantes = etat?.variantes;
  const alerte =
    variantes && variantes.etat !== "active"
      ? {
          absente: "Aucune variante active.",
          perimee: "La sélection ne correspond plus au catalogue.",
          illisible: "Impossible de lire la sélection.",
        }[variantes.etat] + " Vérifiez le comparateur avant de lancer."
      : "";
  const courant =
    etat?.actif && !etat.verrou
      ? visibles.find((l) => l.id === options?.choix[0])
      : undefined;
  const listes = {
    Tous: visibles,
    Disponibles: disponibles,
    Sélectionnés: prets,
    Déposés: visibles.filter((l) => l.date),
    "À vérifier": visibles.filter((l) => !l.date && examen(l)),
    Exclus: visibles.filter((l) => l.motif && !l.date && !examen(l)),
  };
  const requete = normaliser(recherche);
  const lignes = listes[filtre].filter(
    (l) =>
      !requete ||
      normaliser([l.nom, l.poste, l.societe].join(" ")).includes(requete),
  );
  const eligibles = lignes.filter((l) => !l.motif && !l.date);
  const nbRetires = retrait
    ? prets.filter((l) => l.origine === retrait).length
    : 0;
  const modifie =
    !!etat && JSON.stringify(options) !== JSON.stringify(etat.options);
  const bloque =
    busy ||
    etat?.actif ||
    etat?.verrou ||
    incertain ||
    actualisation ||
    !!retrait;
  const invalidite = options ? verifierRythme(options) : "";
  const aide =
    alerte ||
    (!options?.campagnes.length
      ? "Choisissez une campagne."
      : !disponibles.length
        ? "Aucun contact disponible dans cette sélection de campagnes."
        : !prets.length
          ? "Cochez au moins un contact disponible."
          : invalidite);
  const segmentDe = (l: Ligne) =>
    (l.entreprise && options?.segments?.[l.entreprise]) || l.segment;
  const inconnus = prets.filter((l) => !segmentDe(l)).length;
  const revueBloquee =
    busy ||
    incertain ||
    modifie ||
    !!alerte ||
    !!etat?.verrou ||
    !!etat?.etape ||
    !!retrait ||
    actualisation ||
    confirmation;
  function changerSegment(entreprise: string, valeur: string) {
    const exceptions = { ...options?.segments };
    if (valeur) exceptions[entreprise] = valeur as Segment;
    else delete exceptions[entreprise];
    regler({ segments: exceptions });
  }
  function changerCampagne(cle: string) {
    if (!options) return;
    const campagnes = basculer(options.campagnes, cle);
    const ids = new Set(
      etat?.lignes
        .filter((l) => campagnes.includes(l.origine))
        .map((l) => l.id),
    );
    const entreprises = new Set(
      etat?.lignes.filter((l) => ids.has(l.id)).map((l) => l.entreprise),
    );
    regler({
      campagnes,
      choix: options.choix.filter((i) => ids.has(i)),
      segments: Object.fromEntries(
        Object.entries(options.segments ?? {}).filter(([k]) =>
          entreprises.has(k),
        ),
      ),
    });
    filtrer("Tous");
    chercher("");
    demanderRetrait(undefined);
  }
  function regler(delta: Partial<Reglages>) {
    if (options) setOptions({ ...options, ...delta });
    confirmer(false);
    setInfo("");
  }
  return (
    <main className="prospect-drafts">
      <div className="draft-heading">
        <h2>Prospection</h2>
        {modifie && <small role="status">Modifications non enregistrées</small>}
        <button
          className="ev-btn"
          disabled={busy || !!retrait || actualisation}
          onClick={() => {
            confirmer(false);
            if (modifie && !incertain) demanderLecture(true);
            else void action("lire");
          }}
        >
          Actualiser
        </button>
      </div>
      {actualisation && (
        <div className="draft-warning" role="alert">
          <span>Actualiser effacera vos modifications non enregistrées.</span>
          <button className="ev-btn" onClick={() => demanderLecture(false)}>
            Conserver mes choix
          </button>
          <button className="ev-btn" onClick={() => void action("lire")}>
            Abandonner et actualiser
          </button>
        </div>
      )}
      <div className="draft-notice">
        <strong>
          Brouillons uniquement ·{" "}
          {!etat && busy
            ? "Chargement"
            : incertain || !etat
              ? "État à vérifier"
              : etat.verrou
                ? "Vérification du dépôt"
                : etat?.actif
                  ? etat.etape
                    ? "En traitement"
                    : "En attente"
                  : "À l’arrêt"}
        </strong>
        <span>
          Thunderbird · n.chahid@contextelab.ma · Destinataire laissé vide
        </span>
        <span>Aucun envoi ni invitation LinkedIn.</span>
      </div>
      {busy && !etat?.actif && !etat?.verrou && (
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
          {!id && (
            <div className="draft-settings">
              <div className="draft-selection">
                <fieldset disabled={bloque} className="draft-picker">
                  <div className="campaign-form">
                    {noms.size ? (
                      <MultipleChoice
                        field="prospection_campaigns"
                        label="Campagnes"
                        placeholder="Choisir les campagnes"
                        options={[...noms.keys()]}
                        selected={[...noms]
                          .filter(([, cle]) => options.campagnes.includes(cle))
                          .map(([nom]) => nom)}
                        toggle={(nom) => {
                          const cle = noms.get(nom)!;
                          if (prets.some((l) => l.origine === cle)) {
                            confirmer(false);
                            demanderRetrait(cle);
                          } else changerCampagne(cle);
                        }}
                      />
                    ) : (
                      <span>
                        Aucune campagne terminée avec des contacts accessibles.
                      </span>
                    )}
                  </div>
                </fieldset>
              </div>
              <fieldset className="draft-approach">
                <legend>
                  Axe commercial par entreprise
                  {variantes?.etat === "active" &&
                    " · " + variantes.total + " variantes actives"}
                </legend>
                {alerte && (
                  <p role="alert" className="draft-warning">
                    {alerte}
                  </p>
                )}
                {etat.actif && options.approche !== "segmentation" ? (
                  <span>
                    Ancienne approche en cours. Segmentation au prochain
                    lancement.
                  </span>
                ) : (
                  <>
                    <div>
                      {tailles.map((k) => (
                        <section key={k}>
                          <strong>
                            {segments[k].label} · {segments[k].taille}
                          </strong>
                          <small>{segments[k].detail}</small>
                          <b>
                            {prets.filter((l) => segmentDe(l) === k).length}{" "}
                            sélectionné(s)
                            {variantes?.etat === "active" &&
                              " · " + variantes[k] + " variantes"}
                          </b>
                        </section>
                      ))}
                    </div>
                    <small>
                      En mode Auto, l’effectif guide le choix de l’axe. Un choix
                      manuel s’applique à toute l’entreprise.
                    </small>
                    <small>
                      Le modèle choisit une variante approuvée. Seule la
                      salutation est personnalisée.{" "}
                      <a
                        href="http://127.0.0.1:18747/"
                        target="_blank"
                        rel="noreferrer"
                      >
                        Ouvrir le comparateur
                      </a>
                    </small>
                    <small className="draft-structure">
                      Accroche → Accompagnement → Invitation
                    </small>
                    {inconnus > 0 && (
                      <small role="status">
                        Effectif à rechercher pour {inconnus} contact(s). Sans
                        source fiable, la fiche passe en examen humain.
                      </small>
                    )}
                  </>
                )}
              </fieldset>
            </div>
          )}
          {retrait && (
            <div role="alert" className="draft-warning">
              <span>
                Retirer « {groupes.get(retrait)} » décochera {nbRetires}{" "}
                {nbRetires === 1 ? "contact" : "contacts"}.
              </span>
              <button
                className="ev-btn"
                onClick={() => demanderRetrait(undefined)}
              >
                Conserver la campagne
              </button>
              <button
                className="ev-btn"
                onClick={() => changerCampagne(retrait)}
              >
                Retirer et décocher
              </button>
            </div>
          )}
          {!id && (
            <div className="draft-timing">
              <div className="draft-summary">
                <strong>Rythme</strong>
                <span>{invalidite || resume(options)} · Casablanca</span>
                <button
                  className="ev-btn ev-btn-ghost"
                  aria-expanded={rythme}
                  aria-controls="draft-schedule"
                  onClick={() => ouvrirRythme(!rythme)}
                >
                  {rythme ? "Replier" : bloque ? "Détails" : "Modifier"}
                </button>
              </div>
              {rythme && (
                <fieldset
                  id="draft-schedule"
                  className="draft-schedule"
                  disabled={bloque}
                >
                  <legend>Jours et horaires de Casablanca</legend>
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
                    L’intervalle commence à la fin du dossier précédent. La
                    rédaction du suivant s’ajoute à ce délai.
                  </small>
                </fieldset>
              )}
            </div>
          )}
          {etat.incident && (
            <p className="ev-alert ev-alert-error ev-alert-soft" role="alert">
              {etat.incident}
            </p>
          )}
          {!id && etat.depotsJour !== undefined && (
            <div className="draft-quota">
              <strong>
                {etat.depotsJour} / {etat.options.plafond} dépôts aujourd’hui
              </strong>
              <span>
                Historique toutes campagnes · Les suppressions dans Thunderbird
                ne réduisent pas le quota.
              </span>
              {etat.depotsJour >= etat.options.plafond && (
                <b>Plafond atteint</b>
              )}
            </div>
          )}
          {(etat.actif || etat.verrou) && (
            <div className="draft-progress">
              <div role="status">
                <strong>
                  {etat.verrou
                    ? "Dépôt à vérifier"
                    : etat.etape || "En attente"}
                  {courant && " · " + courant.nom}
                </strong>
                <small>
                  {prets.length}{" "}
                  {prets.length === 1 ? "dossier restant" : "dossiers restants"}
                  {etat.prochain &&
                    " · Prochain dossier au plus tôt le " + etat.prochain}
                  {etat.etape && " · Dernière étape observée"}
                </small>
              </div>
              <button
                className="ev-btn ev-btn-primary"
                disabled={busy}
                onClick={() => void action("pause")}
              >
                Mettre en pause
              </button>
            </div>
          )}
          {!id && (
            <>
              <div className="draft-actions">
                <h3>Contacts</h3>
                {!etat.actif &&
                  !etat.verrou &&
                  !incertain &&
                  (confirmation && !aide ? (
                    <>
                      <button
                        className="ev-btn"
                        onClick={() => confirmer(false)}
                      >
                        Annuler
                      </button>
                      <button
                        className="ev-btn ev-btn-primary"
                        disabled={bloque}
                        onClick={() => void action("demarrer")}
                      >
                        Confirmer le dépôt de {prets.length}{" "}
                        {prets.length === 1 ? "brouillon" : "brouillons"}
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        className="ev-btn"
                        disabled={
                          bloque ||
                          !!invalidite ||
                          (!modifie && !visibles.length)
                        }
                        onClick={() => void action("sauver")}
                      >
                        Enregistrer sans lancer
                      </button>
                      <button
                        className="ev-btn ev-btn-primary"
                        aria-describedby="draft-help"
                        disabled={bloque || !!aide}
                        onClick={() => confirmer(true)}
                      >
                        Préparer les brouillons
                        {prets.length ? " (" + prets.length + ")" : ""}
                      </button>
                    </>
                  ))}
              </div>
              <div id="draft-help" role="status">
                {!etat.actif &&
                  !etat.verrou &&
                  !incertain &&
                  (aide ||
                    (confirmation
                      ? "Tous les contacts cochés seront traités, même ceux masqués par les filtres."
                      : "La préparation inclut tous les contacts cochés."))}
              </div>
              {visibles.length > 0 && (
                <>
                  {filtre === "À vérifier" && (
                    <p className="draft-guide">
                      Ouvrez un dossier pour relire les versions refusées ou
                      relancer les contrôles. Les contacts sans texte doivent
                      repasser par le graphe.
                    </p>
                  )}
                  <div
                    className="draft-filters"
                    role="group"
                    aria-label="Contacts des campagnes choisies"
                  >
                    {filtres.map((f) => (
                      <button
                        key={f}
                        type="button"
                        className={filtre === f ? "draft-current" : ""}
                        aria-pressed={filtre === f}
                        onClick={() => filtrer(f)}
                      >
                        {f} <strong>{listes[f].length}</strong>
                      </button>
                    ))}
                  </div>
                  <div className="draft-tools">
                    <input
                      className="ev-input"
                      type="search"
                      aria-label="Rechercher un contact"
                      placeholder="Nom, fonction ou entreprise"
                      value={recherche}
                      onChange={(e) => chercher(e.target.value)}
                    />
                    <button
                      className="ev-btn ev-btn-ghost"
                      disabled={
                        bloque || !eligibles.some((l) => !selection.has(l.id))
                      }
                      onClick={() =>
                        regler({
                          choix: [
                            ...new Set([
                              ...options.choix,
                              ...eligibles.map((l) => l.id),
                            ]),
                          ],
                        })
                      }
                    >
                      {requete || filtre !== "Tous"
                        ? "Sélectionner les résultats"
                        : "Tout sélectionner"}
                    </button>
                    <button
                      className="ev-btn ev-btn-ghost"
                      disabled={bloque || !prets.length}
                      onClick={() => regler({ choix: [] })}
                    >
                      Tout décocher
                    </button>
                  </div>
                </>
              )}
            </>
          )}
          {visibles.length > 0 && (
            <div className={id ? "draft-contacts" : "draft-contacts draft-lot"}>
              {!lignes.length && (
                <p>
                  Aucun contact pour ces filtres.{" "}
                  <button
                    className="ev-btn"
                    onClick={() => {
                      chercher("");
                      filtrer("Tous");
                    }}
                  >
                    Afficher tous les contacts
                  </button>
                </p>
              )}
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
                    <th>Axe commercial</th>
                    <th>Statut</th>
                  </tr>
                </thead>
                <tbody>
                  {lignes.map((l) => (
                    <Fragment key={l.id}>
                      <tr style={{ borderTop: "1px solid #8996a535" }}>
                        {!id && (
                          <td
                            style={{ padding: "10px 0" }}
                            title={l.motif || "Inclure dans la campagne"}
                          >
                            <input
                              className="ev-checkbox ev-checkbox-primary"
                              type="checkbox"
                              aria-label={"Inclure " + l.nom}
                              aria-describedby={"statut-" + l.id}
                              checked={selection.has(l.id)}
                              disabled={bloque || !!l.motif || !!l.date}
                              onChange={() =>
                                regler({ choix: basculer(options.choix, l.id) })
                              }
                            />
                          </td>
                        )}
                        <td>{l.nom}</td>
                        <td>{l.poste || "—"}</td>
                        <td>
                          {l.societe || "—"}
                          {l.effectif ? (
                            <small style={{ display: "block" }}>
                              {l.effectif} salarié(s)
                            </small>
                          ) : null}
                        </td>
                        <td>
                          {l.date ||
                          (l.motif && !l.tailleAVerifier) ||
                          !l.entreprise ||
                          id ||
                          (etat.actif &&
                            options.approche !== "segmentation") ? (
                            l.decision ? (
                              <details>
                                <summary>
                                  {l.decision.combinaison || l.decision.pattern}{" "}
                                  · {l.decision.axe}
                                </summary>
                                {l.decision.accroche && l.decision.offre && (
                                  <small>
                                    Accroche {l.decision.accroche} · Offre{" "}
                                    {l.decision.offre}
                                  </small>
                                )}
                                {l.decision.justification}
                              </details>
                            ) : l.segmentTraite ? (
                              segments[l.segmentTraite].label
                            ) : (
                              "—"
                            )
                          ) : (
                            <select
                              className="draft-segment"
                              aria-label={
                                "Segment de " + l.societe + " pour " + l.nom
                              }
                              disabled={bloque}
                              value={options.segments?.[l.entreprise] ?? ""}
                              onChange={(e) =>
                                changerSegment(l.entreprise!, e.target.value)
                              }
                            >
                              <option value="">
                                Auto ·{" "}
                                {l.segment
                                  ? segments[l.segment].label
                                  : "À rechercher"}
                              </option>
                              {tailles.map((k) => (
                                <option key={k} value={k}>
                                  {segments[k].label} ·{" "}
                                  {segments[k].detail.split(" · ")[0]}
                                </option>
                              ))}
                            </select>
                          )}
                        </td>
                        <td id={"statut-" + l.id}>
                          {l.date ? (
                            <>
                              <b className="draft-done">Déposé</b>
                              <small>{l.date}</small>
                            </>
                          ) : l.motif ? (
                            <>
                              <b className={examen(l) ? "draft-review" : ""}>
                                {examen(l) ? "À vérifier" : "Exclu"}
                              </b>
                              <small>
                                {l.tailleAVerifier
                                  ? "Effectif non vérifié. Relancez la recherche ou choisissez un segment à l’arrêt."
                                  : l.motif.replace(/^Examen humain · /, "")}
                              </small>
                              {(l.reprogrammable || l.examen) && (
                                <button
                                  className="ev-btn ev-btn-ghost"
                                  type="button"
                                  aria-expanded={revue === l.id}
                                  onClick={() =>
                                    ouvrirRevue(
                                      revue === l.id ? undefined : l.id,
                                    )
                                  }
                                >
                                  {revue === l.id
                                    ? "Fermer le dossier"
                                    : "Examiner"}
                                </button>
                              )}
                            </>
                          ) : l.approuvee ? (
                            <b>Version {l.approuvee} approuvée · En file</b>
                          ) : courant?.id === l.id ? (
                            etat.etape || "Prochain dossier"
                          ) : selection.has(l.id) ? (
                            etat.actif ? (
                              "En attente"
                            ) : (
                              "Sélectionné"
                            )
                          ) : (
                            "Disponible"
                          )}
                        </td>
                      </tr>
                      {revue === l.id && (l.reprogrammable || l.examen) && (
                        <tr>
                          <td colSpan={id ? 5 : 6}>
                            <Dossier
                              key={etat.version}
                              ligne={l}
                              actif={etat.actif}
                              bloque={revueBloquee}
                              decider={(r) =>
                                void action(
                                  r.numero ? "valider" : "reprogrammer",
                                  r,
                                )
                              }
                            />
                          </td>
                        </tr>
                      )}
                    </Fragment>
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
                        {l.ecart ? " · " + duree(l.ecart) : ""}
                        {l.examen && !l.examen.versions?.length && (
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

function Dossier({
  ligne,
  actif,
  bloque,
  decider,
}: {
  ligne: Ligne;
  actif: boolean;
  bloque: boolean;
  decider: (r: Reprise) => void;
}) {
  const [choix, choisir] = useState<number>();
  const versions = ligne.examen?.versions;
  return (
    <section className="draft-dossier">
      <strong>
        {ligne.nom} · {ligne.societe}
      </strong>
      {versions?.length ? (
        versions.map((v, i) => (
          <details key={i}>
            <summary>
              Version {i + 1} · {v.decision.combinaison} · {v.objet}
            </summary>
            <p style={{ whiteSpace: "pre-wrap" }}>{v.corps}</p>
            <p>
              <b>Avis du relecteur</b> · {ligne.examen?.motifs[i]?.join(" ")}
            </p>
            {v.erreurs.length ? (
              <small>
                Contrôle de forme non satisfait. Cette version doit être
                régénérée.
              </small>
            ) : (
              ligne.reprogrammable && (
                <button
                  className="ev-btn"
                  disabled={bloque}
                  onClick={() => choisir(i + 1)}
                >
                  Approuver la version {i + 1}
                </button>
              )
            )}
          </details>
        ))
      ) : ligne.examen ? (
        <p>
          Ancienne version sans historique complet. Relisez-la dans « Suivi et
          exclusions » puis relancez les contrôles.
        </p>
      ) : (
        <p>
          Aucun texte à approuver. Vérifiez la fiche dans Twenty avant de
          relancer la recherche et l’identification.
        </p>
      )}
      {ligne.reprogrammable && (
        <button className="ev-btn" disabled={bloque} onClick={() => choisir(0)}>
          Reprogrammer les contrôles
        </button>
      )}
      {bloque && (
        <small>
          Terminez les modifications ou attendez la fin du traitement en cours
          avant de décider.
        </small>
      )}
      {choix !== undefined && (
        <div role="alert" className="draft-warning">
          <span>
            {choix
              ? "Utiliser la version " +
                choix +
                " sans réécriture après contrôle de la fiche et des antécédents."
              : "Relancer tout le parcours. Les éventuels textes refusés seront remplacés."}{" "}
            {actif
              ? "Ajout en fin de file selon le rythme et le plafond actuels."
              : "Ajout au plan sans démarrage."}{" "}
            Brouillon uniquement.
          </span>
          <button className="ev-btn" onClick={() => choisir(undefined)}>
            Annuler
          </button>
          <button
            className="ev-btn ev-btn-primary"
            disabled={bloque}
            onClick={() =>
              decider(
                choix
                  ? { cible: ligne.id, numero: choix }
                  : { cible: ligne.id },
              )
            }
          >
            Confirmer pour {ligne.nom}
          </button>
        </div>
      )}
    </section>
  );
}
