import { useState } from 'react';
import { defineFrontComponent } from 'twenty-sdk/define';
import { getApplicationVariable } from 'twenty-sdk/front-component';

export const CAMPAGNE_COMPOSANT = 'cc5196ed-571d-462a-b810-4aa20b084d38';

type Parametres = {
  rubrique: string;
  brief: { raison?: string; [champ: string]: unknown };
  recherche_metier: boolean;
  fuseau: string;
  jours_actifs: string[];
  heure_debut: string;
  heure_fin: string;
  intervalle_minutes?: number;
  contacts_par_creneau?: number;
};

type Commande =
  | ({ action: 'lancer'; identifiant: string } & Parametres)
  | { action: 'lire_couverture'; identifiant: string };

type Dossier = {
  reference_kerix: string;
  nom: string;
  domaine: string | null;
  dernier_passage: string;
  motif: string;
  prochaine_action: string | null;
};

type Collecte = { identifiant: string; parametres?: Parametres | Pick<Parametres, 'rubrique'> } & (
  | { etat_collecte: 'non_lancee' }
  | { etat_collecte: 'en_cours'; progression: { pages_lues: number; entreprises_recensees: number } }
  | { etat_collecte: 'figee'; effectif_depart: number; dossiers: Dossier[] }
);

export function creerActionsCampagne<T>(identifiant: string, envoyer: (commande: Commande) => Promise<T>) {
  return {
    lancer: (parametres: Parametres) => envoyer({ ...parametres, action: 'lancer', identifiant }),
    lireCouverture: () => envoyer({ action: 'lire_couverture', identifiant }),
  };
}

export async function envoyerCommandeTwenty(commande: Commande): Promise<Collecte> {
  const adresse = getApplicationVariable('URL_SERVICE_KERIX');
  if (!adresse) throw new Error('Renseignez URL_SERVICE_KERIX dans les paramètres de l’application.');
  const url = new URL(adresse);
  if (url.protocol !== 'https:' || url.username || url.password) {
    throw new Error('Choisissez une URL HTTPS pour le service Kerix.');
  }
  const jeton = await globalThis.frontComponentHostCommunicationApi?.requestAccessTokenRefresh?.();
  if (!jeton) throw new Error('La session Twenty est indisponible. Rouvrez le module.');
  const reponse = await fetch(url.href, {
    method: 'POST',
    credentials: 'omit',
    redirect: 'error',
    headers: { Authorization: `Bearer ${jeton}`, 'Content-Type': 'application/json' },
    body: JSON.stringify(commande),
  });
  if (!reponse.ok) {
    const erreur = await reponse.json().catch(() => null);
    throw new Error(erreur?.message ?? `Le service Kerix a répondu avec le statut ${reponse.status}.`);
  }
  return reponse.json();
}

const JOURS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'];
const PARAMETRES_INITIAUX: Parametres = {
  rubrique: '',
  brief: { raison: '' },
  recherche_metier: false,
  fuseau: 'Africa/Casablanca',
  jours_actifs: JOURS,
  heure_debut: '08:00',
  heure_fin: '17:00',
  intervalle_minutes: 10,
  contacts_par_creneau: 4,
};
const PASSAGES: Record<string, string> = {
  kerix: 'Collecte Kerix',
  serp: 'Recherche de domaine',
};
const ACTIONS: Record<string, string> = {
  resoudre_domaine: 'Résoudre le domaine',
  rechercher_personne: 'Rechercher des contacts',
  reprendre: 'Reprendre la recherche de domaine',
  rapprocher: 'Rapprocher la soumission SERP',
};
const MOTIFS: Record<string, string> = {
  site_indique_par_kerix: 'Site officiel indiqué par Kerix',
  site_manquant_ou_invalide: 'Site absent ou inexploitable dans Kerix',
  soumission_serp_a_rapprocher: 'Démarrage de la recherche à rapprocher',
  entree_run_historique_indisponible: 'Entrée du run historique inaccessible',
  dataset_serp_a_relire: 'Résultats de la recherche à relire',
  serp_sans_resultat: 'Aucun résultat de recherche',
  entreprises_indissociables: 'Homonymes sans site officiel confirmé',
  incident_fournisseur_serp: 'Fournisseur indisponible',
  concordance_nom_ville_activite: 'Site officiel confirmé par le nom, la ville et l’activité',
  preuves_insuffisantes: 'Preuves insuffisantes pour confirmer un domaine',
};

export function ResultatCollecte({ collecte }: { collecte: Collecte }) {
  if (collecte.etat_collecte === 'non_lancee') return <p>Collecte à lancer.</p>;
  if (collecte.etat_collecte === 'en_cours') {
    const { pages_lues, entreprises_recensees } = collecte.progression;
    return <p>{pages_lues} page(s) lue(s) · {entreprises_recensees} entreprise(s) recensée(s).
      Actualisez la lecture pour suivre la collecte ou relancez-la après une interruption.</p>;
  }
  return <>
    <p>{collecte.effectif_depart} entreprise(s) dans la cible figée.</p>
    {collecte.dossiers.length > 0 && <table aria-label="Entreprises de la campagne">
      <thead><tr><th>Référence Kerix</th><th>Entreprise</th><th>Domaine</th>
        <th>Dernier passage</th><th>Motif</th><th>Prochaine action</th></tr></thead>
      <tbody>{collecte.dossiers.map((ligne) => <tr key={ligne.reference_kerix}>
        <td>{ligne.reference_kerix}</td><td>{ligne.nom}</td>
        <td>{ligne.domaine ?? 'Aucun domaine confirmé'}</td>
        <td>{PASSAGES[ligne.dernier_passage] ?? ligne.dernier_passage}</td>
        <td>{MOTIFS[ligne.motif] ?? ligne.motif.replaceAll('_', ' ')}</td>
        <td>{ligne.prochaine_action ? (ACTIONS[ligne.prochaine_action] ?? ligne.prochaine_action) : '—'}</td>
      </tr>)}</tbody>
    </table>}
  </>;
}

export function ReglagesCollecte({ identifiant, parametres, rubriqueCollectee, conserve, modifier, lancer }: {
  identifiant: string;
  parametres: Parametres;
  rubriqueCollectee?: string;
  conserve: boolean;
  modifier: <K extends keyof Parametres>(champ: K, valeur: Parametres[K]) => void;
  lancer: () => void;
}) {
  const rubrique = rubriqueCollectee ?? parametres.rubrique;
  const complements = Object.entries(parametres.brief).filter(([champ]) => champ !== 'raison');
  return <>
    <fieldset disabled={conserve}>
      <legend>Réglages de la collecte</legend>
      <label>Rubrique Kerix <input value={rubrique} readOnly={rubriqueCollectee !== undefined}
        onChange={(e) => modifier('rubrique', e.target.value)} /></label>
      <label>Brief de campagne <textarea value={parametres.brief.raison ?? ''}
        onChange={(e) => modifier('brief', { ...parametres.brief, raison: e.target.value })} /></label>
      {conserve && complements.length > 0 && <dl>{complements.map(([champ, valeur]) =>
        <div key={champ}><dt>{champ}</dt><dd>{typeof valeur === 'string' ? valeur : JSON.stringify(valeur)}</dd></div>
      )}</dl>}
      <label><input type="checkbox" checked={parametres.recherche_metier}
        onChange={(e) => modifier('recherche_metier', e.target.checked)} /> Recherche métier</label>
      <label>Fuseau horaire <input value={parametres.fuseau}
        onChange={(e) => modifier('fuseau', e.target.value)} /></label>
      <fieldset>
        <legend>Jours actifs</legend>
        {JOURS.map((jour) => <label key={jour}><input type="checkbox"
          checked={parametres.jours_actifs.includes(jour)}
          onChange={(e) => modifier('jours_actifs', e.target.checked
            ? [...parametres.jours_actifs, jour] : parametres.jours_actifs.filter((actif) => actif !== jour))}
        /> {jour}</label>)}
      </fieldset>
      <label>Début du créneau <input type="time" value={parametres.heure_debut}
        onChange={(e) => modifier('heure_debut', e.target.value)} /></label>
      <label>Fin du créneau <input type="time" value={parametres.heure_fin}
        onChange={(e) => modifier('heure_fin', e.target.value)} /></label>
      <label>Intervalle en minutes <input type="number" min={1} value={parametres.intervalle_minutes}
        onChange={(e) => modifier('intervalle_minutes', Number(e.target.value))} /></label>
      <label>Contacts par créneau <input type="number" min={1} max={4} value={parametres.contacts_par_creneau}
        onChange={(e) => modifier('contacts_par_creneau', Number(e.target.value))} /></label>
    </fieldset>
    <button type="button" onClick={lancer}
      disabled={!identifiant.trim() || !rubrique.trim() || (!conserve && !parametres.brief.raison?.trim())}>
      {conserve ? 'Relancer la collecte' : 'Lancer la collecte'}
    </button>
  </>;
}

export function Campagne() {
  const [identifiant, choisirCampagne] = useState('');
  const [parametres, reglage] = useState(PARAMETRES_INITIAUX);
  const [collecte, afficher] = useState<Collecte>();
  const [occupee, attendre] = useState(false);
  const [erreur, signaler] = useState('');
  const actions = creerActionsCampagne(identifiant.trim(), envoyerCommandeTwenty);
  const configuration = collecte?.parametres;
  const conserve = configuration !== undefined && 'brief' in configuration;
  const reglages = conserve ? configuration : parametres;

  function modifier<K extends keyof Parametres>(champ: K, valeur: Parametres[K]) {
    reglage((precedents) => ({ ...precedents, [champ]: valeur }));
  }

  async function actualiser(lancer: boolean) {
    attendre(true);
    signaler('');
    let suiviActif = lancer;
    let lectureEnCours = false;
    const suivi = lancer ? setInterval(async () => {
      if (lectureEnCours) return;
      lectureEnCours = true;
      try {
        const progression = await actions.lireCouverture();
        if (suiviActif) afficher(progression);
      } catch {
        // La commande de lancement présente sa propre erreur si elle échoue.
      } finally {
        lectureEnCours = false;
      }
    }, 2000) : undefined;
    try {
      const resultat = await (lancer
        ? actions.lancer({ ...reglages, rubrique: configuration?.rubrique ?? reglages.rubrique })
        : actions.lireCouverture());
      afficher(resultat);
    } catch (cause) {
      signaler(cause instanceof Error ? cause.message : 'Le service Kerix est indisponible.');
    } finally {
      suiviActif = false;
      clearInterval(suivi);
      attendre(false);
    }
  }

  return <section aria-label="Campagne Kerix" aria-busy={occupee}>
    <fieldset disabled={occupee}>
      <legend>Campagne Kerix</legend>
      <label>Identifiant de campagne <input value={identifiant} onChange={(e) => {
        choisirCampagne(e.target.value);
        afficher(undefined);
        reglage(PARAMETRES_INITIAUX);
        signaler('');
      }} /></label>
      <ReglagesCollecte identifiant={identifiant} parametres={reglages} rubriqueCollectee={configuration?.rubrique}
        modifier={modifier} conserve={conserve} lancer={() => void actualiser(true)} />
      <button type="button" disabled={!identifiant.trim()} onClick={() => void actualiser(false)}>
        Actualiser la collecte
      </button>
    </fieldset>
    {occupee && <p role="status">Commande en cours…</p>}
    {erreur && <p role="alert">{erreur}</p>}
    {collecte && <ResultatCollecte collecte={collecte} />}
  </section>;
}

export default defineFrontComponent({
  universalIdentifier: CAMPAGNE_COMPOSANT,
  name: 'Campagne Kerix',
  component: Campagne,
});
