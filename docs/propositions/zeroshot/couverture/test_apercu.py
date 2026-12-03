import unittest

from apercu import categorie, choisir, cible_recherche, confirmer, bilan


class Couverture(unittest.TestCase):
    def setUp(self):
        self.e = dict(domaine="exemple.test", generiques=["contact@exemple.test"],
                      candidats=[dict(id="A", email="a@exemple.test", source="site", fonction="DG"),
                                 dict(id="B", email="b@exemple.test", source="site", fonction="Achats")],
                      ordre=["A","B"], decideurs=["A"], verdicts={})

    def test_repli_et_arret_des_frais(self):
        self.assertEqual(categorie(self.e), "generique")
        self.assertEqual(choisir(self.e, 1)["id"], "A")
        self.e["verdicts"]["a@exemple.test"] = "indetermine"
        self.assertEqual(choisir(self.e, 2)["id"], "B")
        confirmer(self.e, "b@exemple.test", "valide")
        self.assertEqual(categorie(self.e), "repli")
        self.assertIsNone(choisir(self.e, 2))
        self.assertFalse(cible_recherche(self.e))

    def test_seconde_opinion_et_denommage(self):
        self.e["candidats"].pop()
        self.e["verdicts"]["a@exemple.test"] = "indetermine"
        self.assertEqual(choisir(self.e, 2)["id"], "A")
        self.e["verdicts"]["a@exemple.test"] = "invalide"
        self.assertIsNone(choisir(self.e, 2))
        compte = bilan([self.e,dict(domaine=None)])
        self.assertEqual((compte["base"],compte["enrichies"]), (2,0))
