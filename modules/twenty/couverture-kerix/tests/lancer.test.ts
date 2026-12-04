/// <reference types="vite/client" />

import assert from 'node:assert/strict';
import { expect, it, vi } from 'vitest';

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

type Parametres = typeof parametres;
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
type ActionsCampagne = {
  lancer(parametres: Parametres): Promise<Collecte>;
  lireCouverture(): Promise<Collecte>;
};

// T015 raccordera ces actions de Campagne.tsx au service authentifié.
// La découverte permet à Vitest d'exécuter chaque scénario avant la création du composant.
const modulesCampagne = import.meta.glob<{
  creerActionsCampagne: (identifiant: string, envoyer: EnvoyerCommande) => ActionsCampagne;
}>('../src/Campagne.tsx');

async function ouvrirCampagne(envoyer: EnvoyerCommande) {
  const charger = modulesCampagne['../src/Campagne.tsx'];
  expect(charger, 'Les actions de campagne Twenty manquent dans src/Campagne.tsx').toBeTypeOf('function');
  const { creerActionsCampagne } = await charger();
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
  const campagne = await ouvrirCampagne(envoyer);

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
  const premiereOuverture = await ouvrirCampagne(envoyer);
  const premierLancement = await premiereOuverture.lancer(structuredClone(parametres));
  expect(premierLancement).toMatchObject({ identifiant, etat_collecte: 'en_cours' });
  expect(envoyer).toHaveBeenCalledWith({ action: 'lancer', identifiant, ...parametres });
  envoyer.mockClear();

  const secondeOuverture = await ouvrirCampagne(envoyer);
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
  const campagne = await ouvrirCampagne(envoyer);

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
  const campagne = await ouvrirCampagne(envoyer);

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
