"""T006 — autorisation des commandes Twenty et compatibilité de l'ordonnanceur."""

import json
import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from prospection import service
from prospection.tests.fixtures.kerix import campagne
from prospection.tests.test_migration_kerix import SCHEMA_HISTORIQUE


class PerimetreCampagne(unittest.TestCase):
    def setUp(self):
        self.base = sqlite3.connect(":memory:")
        self.addCleanup(self.base.close)
        self.base.executescript(SCHEMA_HISTORIQUE)
        self.campagne = dict(campagne("ateliers"), workspace="atelier-est", mode="kerix")
        self.actions = {
            "lancer": {"rubrique": self.campagne["rubrique"], "brief": self.campagne["brief"]},
            "reprendre": {},
            "lire_couverture": {"version_projection": 1},
            "ouvrir_part": {"version_projection": 1, "categorie": "sans_domaine"},
            "inspecter": {"version_graphe": "recette-v1", "passage": 1},
        }
        # Doubler les traitements après autorisation permet de tester la frontière
        # avant la livraison des collectes, des vues et de l'inspection.
        self.kerix = self.enterContext(patch.object(service, "traiter_commande_kerix", create=True))
        self.worker = self.enterContext(patch.object(service, "traiter", autospec=True))

    def commande(self, action):
        return {"action": action, "identifiant": self.campagne["identifiant"],
                **self.actions[action]}

    def appeler_module(self, workspace_authentifie, commande):
        # La configuration de campagne vient du service et l'identité de la
        # session Twenty. Seul le dictionnaire « commande » vient du demandeur.
        contexte = dict(self.campagne, workspace_authentifie=workspace_authentifie,
                        commande=commande)
        return service.executer(self.base, contexte)

    def test_commandes_du_workspace_proprietaire(self):
        for action in self.actions:
            with self.subTest(action=action):
                commande = self.commande(action)
                self.kerix.reset_mock()
                self.worker.reset_mock()
                reponse = self.appeler_module("atelier-est", commande)
                self.assertFalse(self.worker.called, f"La commande {action} a été remise au worker historique")
                self.kerix.assert_called_once_with(self.base, "ateliers", commande)
                self.assertIs(reponse, self.kerix.return_value)

    def verifier_refus(self, workspace_authentifie):
        for action in self.actions:
            ordinaire = self.commande(action)
            usurpee = dict(ordinaire, workspace=workspace_authentifie or "atelier-est",
                           workspace_authentifie="atelier-est")
            for variante, commande in (("ordinaire", ordinaire), ("identité usurpée", usurpee)):
                with self.subTest(action=action, commande=variante):
                    self.kerix.reset_mock()
                    self.worker.reset_mock()
                    with self.assertRaises(PermissionError):
                        self.appeler_module(workspace_authentifie, commande)
                    self.kerix.assert_not_called()
                    self.worker.assert_not_called()

    def test_refus_sans_session_authentifiee(self):
        self.verifier_refus(None)

    def test_refus_depuis_un_autre_workspace(self):
        self.verifier_refus("atelier-ouest")

    def test_campagne_existante_suit_le_parcours_historique(self):
        chemin = Path(service.__file__).parent / "campagnes" / "industrie.json"
        historique = json.loads(chemin.read_text(encoding="utf-8"))
        identite = "https://www.linkedin.com/in/profil-exemple"
        self.base.execute("INSERT INTO decisions VALUES (?, ?, ?, ?, ?)",
                          (historique["identifiant"], identite, "{}", "{}", "twenty-exemple"))
        entree = {"qualification": {"email": "camille@entreprise.example"}, "twenty_id": "twenty-exemple"}
        simulation = {"entree": entree, "version": 1}
        remises = []

        def consommer(base, configuration, etats, *adaptateurs):
            remises.append((configuration["identifiant"], list(etats)))

        self.worker.side_effect = consommer
        with (patch.object(service, "charger", return_value=entree) as charger,
              patch.object(service, "eligible", return_value=True),
              patch.object(service, "simuler", return_value=simulation) as simuler):
            service.executer(self.base, historique)

        charger.assert_called_once_with(self.base, historique, identite)
        simuler.assert_called_once_with(entree)
        self.assertEqual(remises, [(historique["identifiant"], [simulation])])
        self.kerix.assert_not_called()
