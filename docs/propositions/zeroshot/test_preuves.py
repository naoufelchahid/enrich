import unittest

from preuves import controler


class ControleDesPreuves(unittest.TestCase):
    def controle(self, chemin, version=1, verdict="approuve"):
        etat = {
            "entree": {"profil": {"poste": "Achats"}},
            "recherche": {"faits": [{"fait": "Achats"}]},
            "version": version,
            "brouillon": {"objet": "Objet", "corps": "Texte", "preuves": [{"fait": "Achats", "chemin": chemin}]},
            "revue": {"verdict": verdict, "motif": "Relecture"},
        }
        return controler(etat), etat["revue"]

    def test_chemins_et_relecture(self):
        self.assertEqual(self.controle("/poste")[0], "approuve")
        self.assertEqual(self.controle("/recherche/faits/0/fait", verdict="bloque")[0], "bloque")

    def test_reparation_et_derniere_version(self):
        self.assertEqual(self.controle("/invente")[0], "a_corriger")
        signal, revue = self.controle("/recherche/faits/1/fait", version=3)
        self.assertEqual((signal, revue["verdict"], revue["version"]), ("corrections_epuisees", "a_corriger", 3))
