import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { createElement, type ReactNode } from 'react';
import { expect, it, vi } from 'vitest';
import { Campagne, creerActionsCampagne, envoyerCommandeTwenty, ReglagesCollecte, ResultatCollecte } from '../src/Campagne';

const identifiant = 'kerix-ateliers-meknes';
const parametres = {
  rubrique: 'https://kerix.example/rubriques/ateliers-meknes',
  brief: { raison: 'Proposer un suivi de production aux responsables d’atelier.' },
  recherche_metier: false,
  fuseau: 'Africa/Casablanca',
  jours_actifs: ['jeudi'],
  heure_debut: '09:30',
  heure_fin: '11:15',
};

type Parametres = Parameters<ReturnType<typeof creerActionsCampagne>['lancer']>[0];
type Commande =
  | ({ action: 'lancer'; identifiant: string } & Parametres)
  | { action: 'lire_couverture'; identifiant: string };

type Dossier = {
  reference_kerix: string;
  nom: string;
  domaine: string | null;
  categorie: string;
  dernier_passage: string;
  motif: string;
  prochaine_action: string;
};

type Collecte =
  | {
      identifiant: string;
      etat_collecte: 'en_cours';
      progression: { pages_lues: number; entreprises_recensees: number };
    }
  | { identifiant: string; etat_collecte: 'figee'; effectif_depart: number; dossiers: Dossier[] };

type EnvoyerCommande = (commande: Commande) => Promise<Collecte>;
function ouvrirCampagne(envoyer: EnvoyerCommande) {
  return creerActionsCampagne(identifiant, envoyer);
}

const enCours = {
  identifiant,
  etat_collecte: 'en_cours',
  progression: { pages_lues: 1, entreprises_recensees: 2 },
} satisfies Collecte;

const dossiers: Dossier[] = [
  {
    reference_kerix: 'K003',
    nom: 'Atelier Tissir',
    domaine: null,
    categorie: 'sans_domaine',
    dernier_passage: 'recherche de domaine',
    motif: 'Fournisseur indisponible',
    prochaine_action: 'Reprendre la recherche de domaine',
  },
  {
    reference_kerix: 'K001',
    nom: 'Atelier Atlas',
    domaine: 'atelier-atlas.example',
    categorie: 'sans_contact',
    dernier_passage: 'collecte Kerix',
    motif: 'Site officiel indiqué par Kerix',
    prochaine_action: 'Rechercher des contacts',
  },
  {
    reference_kerix: 'K002',
    nom: 'Atelier Zellige',
    domaine: null,
    categorie: 'sans_domaine',
    dernier_passage: 'recherche de domaine',
    motif: 'Homonymes sans site officiel confirmé',
    prochaine_action: 'Consulter le dossier',
  },
];

const figee = {
  identifiant,
  etat_collecte: 'figee',
  effectif_depart: 3,
  dossiers,
} satisfies Collecte;

it('transmet la rubrique, le brief et les réglages saisis au lancement', async () => {
  const envoyer = vi.fn<EnvoyerCommande>().mockResolvedValue(enCours);
  const campagne = ouvrirCampagne(envoyer);

  await campagne.lancer(structuredClone(parametres));

  expect(envoyer).toHaveBeenCalledExactlyOnceWith({ action: 'lancer', identifiant, ...parametres });
});

it.each([
  { libelle: 'la collecte en cours', resultat: enCours },
  { libelle: 'la population déjà figée', resultat: figee },
])('retrouve $libelle lors d’un lancement répété', async ({ resultat }) => {
  const envoyer = vi.fn<EnvoyerCommande>()
    .mockResolvedValueOnce(enCours)
    .mockImplementation(async (commande) => {
      if (commande.action === 'lire_couverture') {
        expect(commande).toEqual({ action: 'lire_couverture', identifiant });
      } else {
        expect(commande).toEqual({ action: 'lancer', identifiant, ...parametres });
      }
      return resultat;
    });
  const premiereOuverture = ouvrirCampagne(envoyer);
  const premierLancement = await premiereOuverture.lancer(structuredClone(parametres));
  expect(premierLancement).toMatchObject({ identifiant, etat_collecte: 'en_cours' });
  expect(envoyer).toHaveBeenCalledWith({ action: 'lancer', identifiant, ...parametres });
  envoyer.mockClear();

  const secondeOuverture = ouvrirCampagne(envoyer);
  const repetition = await secondeOuverture.lancer(structuredClone(parametres));

  expect(envoyer).toHaveBeenCalled();
  expect(repetition).toMatchObject(resultat);
});

it('actualise la progression de la collecte avant le gel', async () => {
  const envoyer = vi.fn<EnvoyerCommande>()
    .mockResolvedValueOnce(enCours)
    .mockResolvedValueOnce({
      identifiant,
      etat_collecte: 'en_cours',
      progression: { pages_lues: 2, entreprises_recensees: 3 },
    });
  const campagne = ouvrirCampagne(envoyer);

  const premierEtat = await campagne.lireCouverture();
  const secondEtat = await campagne.lireCouverture();

  expect(envoyer.mock.calls).toEqual([
    [{ action: 'lire_couverture', identifiant }],
    [{ action: 'lire_couverture', identifiant }],
  ]);
  expect(premierEtat).toMatchObject(enCours);
  expect(secondEtat).toMatchObject({
    identifiant,
    etat_collecte: 'en_cours',
    progression: { pages_lues: 2, entreprises_recensees: 3 },
  });
});

it('conserve les deux dossiers sans domaine et distingue le motif et la suite de chacun', async () => {
  const envoyer = vi.fn<EnvoyerCommande>().mockResolvedValue(structuredClone(figee));
  const campagne = ouvrirCampagne(envoyer);

  const couverture = await campagne.lireCouverture();

  expect(envoyer).toHaveBeenCalledExactlyOnceWith({ action: 'lire_couverture', identifiant });
  assert.equal(couverture.etat_collecte, 'figee');
  expect(couverture).toMatchObject({ identifiant, effectif_depart: 3 });
  expect(couverture.dossiers).toHaveLength(3);
  expect(couverture.dossiers).toEqual(
    expect.arrayContaining([
      expect.objectContaining({ reference_kerix: 'K001', domaine: 'atelier-atlas.example' }),
      expect.objectContaining({
        reference_kerix: 'K002',
        nom: 'Atelier Zellige',
        domaine: null,
        categorie: 'sans_domaine',
        dernier_passage: 'recherche de domaine',
        motif: 'Homonymes sans site officiel confirmé',
        prochaine_action: 'Consulter le dossier',
      }),
      expect.objectContaining({
        reference_kerix: 'K003',
        nom: 'Atelier Tissir',
        domaine: null,
        categorie: 'sans_domaine',
        dernier_passage: 'recherche de domaine',
        motif: 'Fournisseur indisponible',
        prochaine_action: 'Reprendre la recherche de domaine',
      }),
    ]),
  );
});

it('adresse la campagne au service avec le jeton de session fourni par Twenty', async () => {
  const rafraichir = vi.fn().mockResolvedValue('jeton-de-recette');
  const transport = vi.fn().mockResolvedValue(Response.json(figee));
  vi.stubGlobal('frontComponentHostCommunicationApi', { requestAccessTokenRefresh: rafraichir });
  vi.stubGlobal('fetch', transport);
  vi.stubEnv('applicationVariables', JSON.stringify({ URL_SERVICE_KERIX: 'https://service.example/kerix' }));
  try {
    const commande = { action: 'lire_couverture', identifiant } as const;
    await expect(envoyerCommandeTwenty(commande)).resolves.toEqual(figee);
    expect(transport).toHaveBeenCalledExactlyOnceWith('https://service.example/kerix', expect.objectContaining({
      method: 'POST',
      credentials: 'omit',
      redirect: 'error',
      headers: { Authorization: 'Bearer jeton-de-recette', 'Content-Type': 'application/json' },
      body: JSON.stringify(commande),
    }));
    rafraichir.mockResolvedValue('');
    await expect(envoyerCommandeTwenty(commande)).rejects.toThrow(/session Twenty/i);
    expect(transport).toHaveBeenCalledTimes(1);
  } finally {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  }
});

it('affiche les paramètres, la progression et toutes les entreprises sans domaine', () => {
  const { renderToStaticMarkup }: { renderToStaticMarkup: (element: ReactNode) => string } =
    createRequire(import.meta.url)('react-dom/server');
  const formulaire = renderToStaticMarkup(createElement(Campagne));
  for (const libelle of ['Rubrique Kerix', 'Brief de campagne', 'Recherche métier', 'Jours actifs',
    'Fuseau horaire', 'Lancer la collecte', 'Actualiser la collecte']) {
    expect(formulaire).toContain(libelle);
  }
  const progression = renderToStaticMarkup(createElement(ResultatCollecte, { collecte: enCours }));
  expect(progression).toContain('1 page(s) lue(s) · 2 entreprise(s) recensée(s)');
  const tableau = renderToStaticMarkup(createElement(ResultatCollecte, { collecte: figee }));
  expect(tableau).toContain('atelier-atlas.example');
  expect(tableau.match(/Aucun domaine confirmé/g)).toHaveLength(2);
  expect(tableau).toContain('Homonymes sans site officiel confirmé');
  expect(tableau).toContain('Reprendre la recherche de domaine');
});

it('affiche le brief conservé sans raison et permet de relancer la collecte', async () => {
  const { renderToStaticMarkup }: { renderToStaticMarkup: (element: ReactNode) => string } =
    createRequire(import.meta.url)('react-dom/server');
  const configuration = { ...parametres, brief: { offre: 'Étude d’atelier', langue: 'français' } };
  const lecture = { ...enCours, parametres: configuration };
  const lire = vi.fn<(commande: Commande) => Promise<typeof lecture>>().mockResolvedValue(lecture);
  const collecte = await creerActionsCampagne(identifiant, lire).lireCouverture();
  expect(lire).toHaveBeenCalledExactlyOnceWith({ action: 'lire_couverture', identifiant });

  const formulaire = renderToStaticMarkup(createElement(ReglagesCollecte, {
    identifiant, parametres: collecte.parametres, conserve: true, modifier: vi.fn(), lancer: vi.fn(),
  }));
  expect(formulaire).toContain('Étude d’atelier');
  expect(formulaire).toContain('français');
  expect(formulaire).toMatch(/<input type="checkbox"\/> Recherche métier/);
  expect(formulaire).toContain('<button type="button">Relancer la collecte</button>');
});

it('affiche la rubrique déjà collectée et laisse saisir le brief absent du journal', () => {
  const { renderToStaticMarkup }: { renderToStaticMarkup: (element: ReactNode) => string } =
    createRequire(import.meta.url)('react-dom/server');
  const reglages = {
    identifiant, parametres: { ...parametres, rubrique: '', brief: {} },
    rubriqueCollectee: parametres.rubrique, conserve: false, modifier: vi.fn(), lancer: vi.fn(),
  };
  const formulaire = renderToStaticMarkup(createElement(ReglagesCollecte, reglages));
  expect(formulaire).toContain(`readOnly="" value="${parametres.rubrique}"`);
  expect(formulaire).toContain('<textarea></textarea>');
  expect(formulaire).toContain('<button type="button" disabled="">Lancer la collecte</button>');
});
