"""Réserver une dépense Kerix au point de démarrage, sur le journal partagé."""
import hashlib
import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from prospection.couverture import lots
from prospection.couverture.journal import initialiser


class LotsKerix(unittest.TestCase):
    def setUp(self):
        dossier = self.enterContext(TemporaryDirectory())
        chemin = Path(dossier) / "journal.sqlite"
        self.db = self.enterContext(closing(sqlite3.connect(chemin)))
        self.autre = self.enterContext(closing(sqlite3.connect(chemin)))
        initialiser(self.db)
        self.appels = []

    def soumettre(self, lot, membres):
        self.appels.append((lot, membres))
        return {ref: {"verdict": "rejete"} for ref in membres}

    def executer(self, famille, passage, acteur="acteur-a", campagne="campagne"):
        return lots.executer(self.db, campagne, famille, passage, acteur,
                             lambda db: {"K1": f"valeur-{passage}"}, 5, self.soumettre)

    def test_plafonds_par_entreprise_et_serp_distinct(self):
        for famille, maximum in [("serp", 1), ("recherche", 3), ("verification", 2)]:
            for passage in range(1, maximum + 1):
                self.executer(famille, passage)
                self.executer(famille, passage, acteur="acteur-b")
            with self.assertRaises(ValueError):
                self.executer(famille, maximum + 1)
            with self.assertRaises(ValueError):
                self.executer(famille, 0)
        self.executer("verification", 1, campagne="autre")
        self.assertEqual(len(self.appels), 7)
        self.assertEqual(len({lot for lot, _ in self.appels}), 7)

    def test_relecture_avant_chaque_fragment(self):
        def soumettre(lot, membres):
            journal = self.autre.execute("""SELECT campagne, entreprise, famille, passage, acteur, etat
                FROM entrees_lots_kerix e JOIN lots_kerix l ON e.lot=l.id WHERE lot=?""", (lot,))
            self.assertCountEqual(list(journal), [("campagne", ref, "recherche", 1, "acteur", "reserve")
                                                  for ref in membres])
            self.assertFalse(self.db.in_transaction)
            if not self.appels:
                with self.autre:
                    self.autre.execute("INSERT INTO decisions VALUES (?,?,?,?,NULL)", (
                        "campagne", "personne", json.dumps({"entreprise": "K3", "verdict": "correspond",
                                                          "email": "a@k3.example"}),
                        json.dumps({"verdict": "accepte"})))
            return self.soumettre(lot, membres)

        lots.executer(self.db, "campagne", "recherche", 1, "acteur",
                      lambda db: {ref: ref for ref in ("K1", "K2", "K3", "K4")}, 2, soumettre)
        self.assertEqual([list(membres) for _, membres in self.appels], [["K1", "K2"], ["K4"]])

    def test_reservation_incertaine_bloque_aussi_les_autres_besoins(self):
        def interruption(lot, membres):
            raise ConnectionError()

        with self.assertRaises(ConnectionError):
            lots.executer(self.db, "campagne", "verification", 1, "primaire",
                          lambda db: {"K1": "a@exemple.ma"}, 50, interruption)
        self.assertEqual(self.autre.execute("SELECT etat FROM lots_kerix").fetchone(), ("incertain",))
        for famille, passage in [("verification", 2), ("recherche", 1), ("serp", 1)]:
            lots.executer(self.autre, "campagne", famille, passage, "autre",
                          lambda db: {"K1": "b@exemple.ma", "K2": "libre"}, 50, self.soumettre)
        self.assertEqual([list(m) for _, m in self.appels], [["K2"]] * 3)

    def test_verdict_deja_acquis_et_reserve_qualifiee(self):
        qualification = {"verdict": "correspond", "entreprise": "K1", "email": "a@exemple.ma"}
        controle = {"verdict": "rejete", "brut": {"email": qualification["email"]}}
        with self.autre:
            self.autre.executemany("INSERT INTO decisions VALUES (?,?,?,?,NULL)", [
                ("campagne", "A", json.dumps(qualification), json.dumps(controle)),
                ("campagne", "B", json.dumps(dict(qualification, entreprise="K2", email="b@k2.example")), "null")])
        acquis = lots.executer(self.db, "campagne", "verification", 1, "acteur-a",
                               lambda db: {"K1": " A@EXEMPLE.MA "}, 2, self.soumettre)
        self.assertEqual(acquis, {"K1": controle})
        self.assertEqual(self.appels, [])
        lots.executer(self.db, "campagne", "recherche", 2, "recherche-par-profil",
                      lambda db: {"K1": "profil-a", "K2": "profil-b"}, 2, self.soumettre)
        self.assertEqual([m for _, m in self.appels], [{"K1": "profil-a"}])

    def test_echec_ecriture_atomique_en_autocommit(self):
        self.db.isolation_level = None
        with self.assertRaises(TypeError):
            lots.executer(self.db, "campagne", "recherche", 1, "acteur",
                          lambda db: {"K1": "profil-a", "K2": "profil-b"}, 2,
                          lambda lot, membres: {"K1": {"trouve": True}, "K2": object()})
        etats = self.autre.execute("""SELECT etat, resultat FROM lots_kerix l
            JOIN entrees_lots_kerix e ON l.id=e.lot""").fetchall()
        self.assertEqual(etats, [("reserve", None), ("reserve", None)])

    def test_admission_historique_rattachee_au_profil_exact(self):
        config = {"identifiant": "campagne", "brief": {}, "rubrique": "agriculture"}
        version = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
        with self.db:
            for ref in ("ancienne", "actuelle"):
                contenu = json.dumps({"entreprise": ref})
                empreinte = hashlib.sha256(contenu.encode()).hexdigest()
                self.db.execute("INSERT INTO profils VALUES (?,?,?,?)", (
                    version, "identite", empreinte, contenu))
            self.db.execute("INSERT INTO decisions VALUES (?,?,?,?,?)", (
                "campagne", "identite", json.dumps({"profil_sha256": empreinte, "verdict": "correspond",
                                                    "email": "a@exemple.ma"}),
                json.dumps({"verdict": "accepte"}), "lien-twenty"))
        lots.executer(self.db, "campagne", "recherche", 1, "acteur",
                      lambda db: {"ancienne": "a", "actuelle": "b"}, 50, self.soumettre,
                      version_profils=version)
        self.assertEqual([m for _, m in self.appels], [{"ancienne": "a"}])

    def test_ligne_absente_et_fragment_suivant(self):
        def soumettre(lot, membres):
            resultats = self.soumettre(lot, membres)
            resultats.pop("K2", None)
            return resultats

        acquis = lots.executer(self.db, "campagne", "recherche", 1, "acteur",
                               lambda db: dict.fromkeys(("K1", "K2", "K3"), "domaine"), 2, soumettre)
        self.assertEqual([list(m) for _, m in self.appels], [["K1", "K2"], ["K3"]])
        self.assertEqual(acquis["K1"], acquis["K3"])
        self.assertEqual(acquis["K2"]["motif"], "ligne_absente")
        self.assertEqual(acquis["K2"]["verdict"], "attente_technique")

    def test_rattachement_adresse_revalide_entre_acteurs_et_passages(self):
        lots.executer(self.db, "campagne", "verification", 1, "primaire",
                      lambda db: {"K1": "a@exemple.ma"}, 2, self.soumettre)
        lots.executer(self.autre, "campagne", "verification", 2, "secondaire",
                      lambda db: {"K2": " A@EXEMPLE.MA ", "K3": "b@exemple.ma"}, 2, self.soumettre)
        self.assertEqual([m for _, m in self.appels],
                         [{"K1": "a@exemple.ma"}, {"K3": "b@exemple.ma"}])

    def test_rejet_explicite_epargne_le_passage_suivant_pour_une_autre_adresse(self):
        def verifier(passage, adresse):
            return lots.executer(self.db, "campagne", "verification", passage, "acteur",
                                 lambda db: {"K1": adresse}, 5, self.soumettre)
        rejet = verifier(1, "a@exemple.ma")
        self.assertEqual(verifier(2, " A@EXEMPLE.MA "), rejet)
        self.assertEqual(len(self.appels), 1)
        verifier(2, "b@exemple.ma")
        self.assertEqual([m for _, m in self.appels], [{"K1": "a@exemple.ma"}, {"K1": "b@exemple.ma"}])

    def test_plafond_de_verification_compte_les_runs_historiques_et_natifs(self):
        from prospection.verification import ACTEUR

        alice, bob, carole = ("alice@atelier.ma", "bob@atelier.ma", "carole@atelier.ma")
        libre = {"K2": "emma@libre.ma"}
        for campagne, groupes, natif, attendus in (
            ("groupe", [(alice, bob)], False, {"K1": carole, **libre}),
            ("separes", [(alice,), (bob,)], False, libre),
            ("mixte", [(bob,)], True, libre),
            ("indetermine", [(alice,), (bob,)], False, libre),
        ):
            with self.subTest(campagne=campagne):
                verdicts = {adresse: {"verdict": "rejete", "brut": {"email": adresse}} for adresse in (alice, bob)}
                if campagne == "indetermine":
                    verdicts[bob]["verdict"] = "attente_technique"

                def soumettre_primaire(lot, membres):
                    with self.db:
                        self.db.execute("INSERT INTO runs VALUES (?,?,?)", (lot, "run-natif", "dataset-natif"))
                    return {ref: verdicts[adresse] for ref, adresse in membres.items()}

                if natif:
                    lots.executer(self.db, campagne, "verification", 1, ACTEUR,
                                  lambda db: {"K1": alice}, 5, soumettre_primaire)

                datasets = {}
                entrees = {}
                with self.db:
                    for numero, adresses in enumerate(groupes, 1):
                        cle = lots.cle_historique(campagne, adresses)
                        datasets[cle] = {adresse: verdicts[adresse] for adresse in adresses}
                        run = f"run-{campagne}-{numero}"
                        entrees[run] = {"emails": list(adresses)}
                        self.db.execute("INSERT INTO runs VALUES (?,?,?)", (cle, run, f"dataset-{campagne}-{numero}"))
                    self.db.executemany("INSERT INTO rattachements_kerix VALUES (?,?,?,?)",
                                        ((campagne, "K1", adresse, adresse) for adresse in (alice, bob, carole)))

                def lire(cle, adresses):
                    self.assertCountEqual(adresses, datasets[cle])
                    return datasets.pop(cle)

                def verifier(selection):
                    return lots.executer(self.autre, campagne, "verification", 2, "secondaire",
                                         lambda db: selection, 5, self.soumettre, lire_historique=lire,
                                         acteur_lecture=ACTEUR, lire_entree_run=entrees.get)

                self.appels.clear()
                for adresse in (alice, bob):
                    self.assertEqual(verifier({"K1": adresse}), {"K1": verdicts[adresse]})
                self.assertEqual(self.appels, [])
                self.assertEqual(datasets, {})
                verifier({"K1": carole, **libre})
                self.assertEqual([membres for _, membres in self.appels], [attendus])

    def test_lecteur_du_run_natif_secondaire_depuis_le_premier_passage(self):
        adresse = "amina@atelier.ma"

        def soumettre(lot, membres):
            with self.db:
                self.db.execute("INSERT INTO runs VALUES (?,?,?)", (lot, "run-distinct", "dataset-distinct"))
            raise ConnectionError("lecture interrompue")

        with self.assertRaises(ConnectionError):
            lots.executer(self.db, "campagne", "verification", 2, "acteur-distinct",
                          lambda db: {"K1": adresse}, 5, soumettre)
        lot, = self.db.execute("SELECT cle FROM runs").fetchone()
        preuve = {"verdict": "accepte", "brut": {"email": adresse}}

        def relire(cle, adresses):
            self.assertEqual((cle, adresses), (lot, [adresse]))
            return {adresse: preuve}

        acquis = lots.executer(self.autre, "campagne", "verification", 1, "autre-acteur",
                               lambda db: {"K1": adresse}, 5, self.soumettre, lire_historique=relire)
        self.assertEqual(acquis, {"K1": preuve})
        self.assertEqual(self.appels, [])
