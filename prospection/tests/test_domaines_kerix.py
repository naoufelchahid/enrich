"""T011 — passage SERP, application par clé Kerix et reprise (FR-002, FR-013).

Point d'entrée proposé à T014 : resoudre(base, campagne, fiches, fournisseur,
acteur=..., horloge=...) prend les fiches déjà figées et rend les dossiers par
référence Kerix. Les actions proposées sont « reprendre » pour un incident
de recherche et « rapprocher » pour un démarrage incertain.
Le double fournisseur parle le format interne du contrat de
lots : soumettre(acteur, requetes) rend les références Apify, lire_resultats(run)
rend des lignes normalisées, et rapprocher(acteur, requetes, ...) rend les
exécutions candidates. Les requêtes sont indexées par référence Kerix.
"""

import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from prospection.couverture.journal import initialiser
from prospection.tests.fixtures.kerix import domaines, horloge


ACTEUR = "apify~google-search-scraper"


class DomainesKerix(unittest.TestCase):
    def setUp(self):
        dossier = self.enterContext(TemporaryDirectory())
        self.chemin = Path(dossier) / "journal.sqlite3"
        with self.ouvrir() as base:
            initialiser(base)

        jeu = domaines()
        self.campagne = dict(jeu["campagne"], mode="kerix", version_graphe="recette-v1")
        fiches = {fiche["id"]: fiche for page in jeu["pages"].values() for fiche in page["fiches"]}
        self.fiches = list(fiches.values())
        # Même nom que K002, mais autre ville. Le nom seul ne relie pas les résultats.
        fiches["K003"].update(nom="Atelier K002", ville="Fès")
        self.officiel, = jeu["serp"]["K002"]
        est, ouest = jeu["serp"]["K003"]
        homonymes = [
            dict(est, titre="Atelier K002", extrait="Atelier K002 — Usinage à Rabat."),
            dict(ouest, titre="Atelier K002", extrait="Atelier K002 — Menuiserie à Fès."),
        ]
        hors_rubrique = dict(self.officiel, entreprise="HORS", url="https://hors.example")
        incident = {"entreprise": "K004", "incident": str(jeu["serp"]["K004"])}
        self.run = {"id": "run-serp-1", "defaultDatasetId": "dataset-serp-1", "status": "SUCCEEDED"}
        self.fournisseur = Mock(spec_set=["soumettre", "lire_resultats", "rapprocher"])
        self.fournisseur.soumettre.return_value = self.run
        # La première ligne est étrangère et le résultat positif arrive en dernier.
        self.fournisseur.lire_resultats.return_value = [hors_rubrique, *homonymes, incident, self.officiel]
        self.fournisseur.rapprocher.return_value = []

    def ouvrir(self):
        return closing(sqlite3.connect(self.chemin))

    def resoudre(self, base, fournisseur=None, *, heure=horloge):
        from prospection.couverture.domaines import resoudre

        return resoudre(base, self.campagne, self.fiches,
                        self.fournisseur if fournisseur is None else fournisseur,
                        acteur=ACTEUR, horloge=heure)

    def test_lot_serp_groupe_seulement_les_sites_manquants(self):
        with self.ouvrir() as base:
            dossiers = self.resoudre(base)

        self.fournisseur.soumettre.assert_called_once()
        acteur, requetes = self.fournisseur.soumettre.call_args.args
        self.assertEqual(acteur, ACTEUR)
        self.assertCountEqual(requetes, ["K002", "K003", "K004"])
        self.assertEqual(
            {ref: (entree["nom"], entree["ville"], entree["activite"]) for ref, entree in requetes.items()},
            {
                "K002": ("Atelier K002", "Meknès", "Usinage"),
                "K003": ("Atelier K002", "Fès", "Usinage"),
                "K004": ("Atelier K004", "Meknès", "Usinage"),
            },
        )
        self.assertEqual(dossiers["K001"]["domaine"], "atelier-k001.example")

    def test_applique_par_cle_et_distingue_homonymes_et_incident(self):
        with self.ouvrir() as base:
            dossiers = self.resoudre(base)

        self.assertCountEqual(dossiers, ["K001", "K002", "K003", "K004"])
        self.assertEqual(
            {ref: dossier["domaine"] for ref, dossier in dossiers.items()},
            {"K001": "atelier-k001.example", "K002": "atelier-k002.example", "K003": None, "K004": None},
        )
        self.assertEqual(dossiers["K002"]["source"], self.officiel["url"])
        homonymes, incident = dossiers["K003"], dossiers["K004"]
        self.assertEqual(homonymes["etat_resolution"], "sans_domaine")
        self.assertTrue(homonymes["motif"])
        self.assertEqual(incident["etat_resolution"], "incident")
        self.assertTrue(incident["motif"])
        self.assertNotEqual(incident["motif"], homonymes["motif"])
        self.assertEqual(incident["prochaine_action"], "reprendre")
        self.assertNotEqual(incident["prochaine_action"], homonymes["prochaine_action"])

    def test_reprise_apres_soumission_incertaine_ne_redemarre_pas_le_lot(self):
        recus = []
        copie = self.chemin.with_name("journal-coupure.sqlite3")

        def soumettre(acteur, requetes):
            recus.append(dict(self.run, acteur=acteur, input=requetes, startedAt=horloge().isoformat()))
            # Capturer l’état validé à la réception, avant le traitement du délai dépassé.
            with self.ouvrir() as source, closing(sqlite3.connect(copie)) as destination:
                source.backup(destination)
            raise TimeoutError("Réponse de démarrage perdue après réception par Apify")

        self.fournisseur.soumettre.side_effect = soumettre
        with self.ouvrir() as base:
            try:
                self.resoudre(base)
            except TimeoutError:
                pass
        self.fournisseur.soumettre.assert_called_once()
        self.fournisseur.lire_resultats.assert_not_called()
        recu, = recus

        # Le client de reprise voit deux exécutions compatibles et ne peut en choisir une.
        reprise = Mock(spec_set=["soumettre", "lire_resultats", "rapprocher"])
        reprise.rapprocher.return_value = [
            recu, dict(recu, id="run-serp-2", defaultDatasetId="dataset-serp-2"),
        ]
        with closing(sqlite3.connect(copie)) as base:
            dossiers = self.resoudre(base, reprise, heure=lambda: horloge().replace(minute=5))

        reprise.rapprocher.assert_called()
        self.assertEqual(reprise.rapprocher.call_args.args[:2], (ACTEUR, recu["input"]))
        reprise.soumettre.assert_not_called()
        reprise.lire_resultats.assert_not_called()
        self.assertCountEqual(dossiers, ["K001", "K002", "K003", "K004"])
        for ref in ("K002", "K003", "K004"):
            with self.subTest(ref=ref):
                self.assertIsNone(dossiers[ref]["domaine"])
                self.assertEqual(dossiers[ref]["etat_resolution"], "incident")
                self.assertEqual(dossiers[ref]["prochaine_action"], "rapprocher")
