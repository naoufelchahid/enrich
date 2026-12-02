import unittest
from unittest.mock import Mock

from prospection.graphe import simuler


class RechercheMetier(unittest.TestCase):
    def test_recherche_reutilisee_pour_correction(self):
        note = {"statut": "documente", "faits": [{"fait": "suivi de chantier",
                "source": "https://exemple.ma/missions", "extrait": "suivi de chantier"}]}
        chercheur = Mock(return_value=note)
        redacteur = Mock(return_value={"objet": "Chantier", "corps": "Exemple",
            "preuves": [{"chemin": "/recherche/faits/0/fait", "fait": "suivi de chantier"}]})
        relecteur = Mock(side_effect=[{"verdict": "a_corriger"}, {"verdict": "approuve"}])
        etat = simuler({"recherche_browsentic": True}, redacteur, relecteur, chercheur)
        chercheur.assert_called_once()
        self.assertEqual(redacteur.call_args.args[0]["recherche"], note)
        self.assertEqual(etat["revue"]["version"], 2)

    def test_sources_insuffisantes(self):
        redacteur = Mock()
        note = {"statut": "insuffisant", "faits": []}
        etat = simuler({"recherche_browsentic": True}, redacteur, Mock(), lambda _: note)
        redacteur.assert_not_called()
        self.assertEqual(etat["revue"]["verdict"], "bloque")

    def test_panne_technique(self):
        with self.assertRaisesRegex(RuntimeError, "extension"):
            simuler({"recherche_browsentic": True}, Mock(), Mock(),
                    lambda _: {"statut": "incident_technique", "limites": "extension absente"})
