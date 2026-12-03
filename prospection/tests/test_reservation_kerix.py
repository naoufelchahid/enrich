"""FR-001, FR-011, FR-013 et SC-007 au point de démarrage des runs de vérification."""

import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, call
from urllib.parse import parse_qs, urlsplit

from prospection.admission import traiter_lot
from prospection.collecte import Apify
from prospection.tests.fixtures.kerix import PRIMAIRE, arbitrages, horloge, reprise
from prospection.verification import qualifier, verifier
from prospection.worker import initialiser


class Acteur:
    """Un POST accepté crée un run distant, même si sa réponse se perd."""

    def __init__(self):
        self.runs = {}
        self.lots = []
        self.apres_demarrage = Mock()
        self.lire_dataset = Mock(return_value=[])

    def client(self):
        client = Apify("")
        client.appeler = self.appeler
        return client

    def appeler(self, chemin, donnees=None):
        url = urlsplit(chemin)
        if url.path == f"acts/{PRIMAIRE}/runs":
            if donnees is None:
                return {"data": {"items": list(self.runs.values())}}
            numero = str(len(self.runs) + 1)
            self.lots.append(tuple(sorted(donnees["emails"])))
            run = {"id": "run-" + numero, "defaultDatasetId": "dataset-" + numero,
                   "status": "SUCCEEDED", "acteur": PRIMAIRE, "input": donnees,
                   "startedAt": horloge().isoformat()}
            self.runs[run["id"]] = run
            self.apres_demarrage()
            return {"data": run}
        if url.path.startswith("actor-runs/"):
            return {"data": self.runs[url.path.split("/")[1]]}
        if url.path.startswith("datasets/") and url.path.endswith("/items"):
            if int(parse_qs(url.query)["offset"][0]) == 0:
                return self.lire_dataset(url.path.split("/")[1])
            return []
        raise AssertionError(f"Appel fournisseur inattendu : {chemin}")


def profils(personnes):
    return {
        p["id"]: {**p, "emails": [{"email": p["email"]}],
                  "currentPosition": [{"company": {"website": p["source"]}}]}
        for p in personnes
    }


class ReservationKerix(unittest.TestCase):
    def setUp(self):
        dossier = TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        chemin = Path(dossier.name) / "journal.sqlite"
        self.base = sqlite3.connect(chemin)
        self.addCleanup(self.base.close)
        self.reprise = sqlite3.connect(chemin)
        self.addCleanup(self.reprise.close)
        self.base.execute("CREATE TABLE runs(cle TEXT PRIMARY KEY, run TEXT, dataset TEXT)")
        initialiser(self.base)
        self.jeu = reprise("demarrage")
        self.campagne = self.jeu["campagne"]["identifiant"]
        self.acteur = Acteur()

    def verifier(self, base, adresses):
        return verifier(self.acteur.client(), base, self.campagne, adresses)

    def traiter(self, base, selection, qualification=qualifier):
        traiter_lot(base, self.campagne, selection, self.acteur.client(),
                    lambda identite, *_: "twenty-" + identite, qualification=qualification)

    def test_deux_reprises_ne_reservent_qu_une_fois_chaque_membre(self):
        k001, k002, k003 = self.jeu["candidats"][:3]
        autre_k002 = dict(k002, id="K002-B", nom="Idriss Rami", fonction="Coordinateur",
                          email="idriss.rami@atelier-k002.example",
                          extrait="Idriss Rami est coordinateur chez Atelier K002.")
        self.acteur.lire_dataset.side_effect = ConnectionError("Dataset interrompu")
        try:
            self.traiter(self.base, profils([k001]))
        except ConnectionError:
            pass  # Le service peut aussi rendre un état à reprendre.
        self.acteur.lire_dataset.assert_called_once_with("dataset-1")
        self.acteur.lire_dataset.side_effect = None
        self.acteur.lire_dataset.reset_mock()

        # La seconde reprise entre pendant le POST de la première, avant son reçu.
        def seconde_reprise():
            self.acteur.apres_demarrage.side_effect = None
            self.traiter(self.reprise, profils([autre_k002, k003]))

        self.acteur.apres_demarrage.side_effect = seconde_reprise
        self.traiter(self.base, profils([k001, k002]))
        self.assertEqual(self.acteur.lots, [(k001["email"],), (k002["email"],), (k003["email"],)])
        self.assertIn(call("dataset-1"), self.acteur.lire_dataset.call_args_list)

    def test_admission_concurrente_retire_l_entreprise_avant_le_demarrage(self):
        jeu = arbitrages()["accepte"]
        admise, repli = jeu["decouverte"][:2]
        restante = self.jeu["candidats"][1]
        selection = profils([repli, restante])
        self.acteur.lire_dataset.side_effect = lambda dataset: (
            jeu["verification_1"] if dataset == "dataset-1" else [])

        def qualifier_pendant_admission(profil):
            decision = qualifier(profil)
            if profil["id"] == restante["id"]:
                # Une autre connexion admet A alors que B figure déjà dans la sélection.
                self.traiter(self.reprise, profils([admise]))
            return decision

        self.traiter(self.base, selection, qualifier_pendant_admission)
        lien = self.base.execute("SELECT twenty_id FROM decisions WHERE campagne=? AND identite=?",
                                 (self.campagne, admise["id"])).fetchone()
        self.assertEqual(lien, ("twenty-" + admise["id"],))
        self.assertEqual(self.acteur.lots, [(admise["email"],), (restante["email"],)])

    def test_soumission_incertaine_reste_reservee_apres_deux_reprises(self):
        adresses = [p["email"] for p in self.jeu["candidats"]]

        def perdre_reponse():
            # Le rapprochement est ambigu dès la coupure, même avec l'historique distant.
            self.acteur.runs["run-exterieur"] = dict(
                self.acteur.runs["run-1"], id="run-exterieur", defaultDatasetId="dataset-exterieur")
            self.jeu["demarrer"]()

        self.acteur.apres_demarrage.side_effect = perdre_reponse
        try:
            self.verifier(self.base, adresses)
        except ConnectionError:
            pass
        self.assertEqual(self.acteur.lots, [tuple(sorted(adresses))])
        self.acteur.apres_demarrage.side_effect = None
        # Les deux datasets contiennent un verdict exploitable s'ils sont appliqués.
        self.acteur.lire_dataset.return_value = arbitrages()["accepte"]["verification_1"]
        for numero, (base, lecteur) in enumerate(((self.reprise, self.base),
                                                  (self.base, self.reprise)), start=1):
            resultats = self.verifier(base, adresses)
            liens = lecteur.execute(
                "SELECT run, dataset FROM runs WHERE run IS NOT NULL OR dataset IS NOT NULL"
            ).fetchall()

            # Éprouver la réservation persistée sans toucher à la reprise suivante.
            # Sur une copie du journal, seule l'entreprise témoin doit pouvoir démarrer.
            temoin = "amina@atelier-temoin.example"
            acteur_sonde = Acteur()
            acteur_sonde.runs = self.acteur.runs.copy()
            with closing(sqlite3.connect(":memory:")) as copie:
                lecteur.backup(copie)
                verifier(acteur_sonde.client(), copie, self.campagne, [*adresses, temoin])

            with self.subTest(reprise=numero, controle="démarrages du lot incertain"):
                self.assertEqual(self.acteur.lots, [tuple(sorted(adresses))])
            with self.subTest(reprise=numero, controle="rattachement définitif"):
                self.assertEqual(liens, [])
            with self.subTest(reprise=numero, controle="application du dataset"):
                self.assertFalse(any(r["verdict"] == "accepte" for r in resultats.values()))
            with self.subTest(reprise=numero, controle="membres encore réservés"):
                self.assertEqual(acteur_sonde.lots, [(temoin,)])

    def test_lot_vide_a_la_proposition_ou_apres_relecture(self):
        self.verifier(self.base, self.jeu["lot_vide"])
        self.assertEqual(self.acteur.lots, [])

        jeu = arbitrages()["accepte"]
        admise, repli = jeu["decouverte"][:2]
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        self.traiter(self.base, profils([admise]))
        self.assertEqual(self.acteur.lots, [(admise["email"],)])
        self.traiter(self.reprise, profils([repli]))
        self.assertEqual(self.acteur.lots, [(admise["email"],)],
                         "Après admission, le dernier membre proposé doit sortir du lot")

    def test_fragments_disjoints_sans_redemarrage_des_membres_acquis(self):
        # Le vérificateur primaire accepte 5 000 adresses par run.
        adresses = [f"amina@atelier-{i:04d}.example" for i in range(5001)]
        self.verifier(self.base, adresses)
        lots = self.acteur.lots
        self.assertCountEqual([len(lot) for lot in lots], [5000, 1])
        self.assertCountEqual([email for lot in lots for email in lot], adresses)

        # Une sélection partielle recoupe les deux fragments du même passage.
        selection = [lot[0] for lot in lots]
        self.verifier(self.reprise, selection)
        self.assertEqual(len(lots), 2, f"Fragments supplémentaires soumis : {lots[2:]}")
