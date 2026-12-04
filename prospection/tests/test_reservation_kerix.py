"""FR-001, FR-011, FR-013 et SC-007 au point de démarrage des runs de vérification."""

import hashlib
import json
import sqlite3
import unittest
from contextlib import closing
from http.client import IncompleteRead
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, call, patch
from urllib.parse import parse_qs, urlsplit

from prospection.admission import traiter_lot
from prospection.collecte import Apify
from prospection.couverture.lots import executer
from prospection.tests.fixtures.kerix import PRIMAIRE, arbitrages, horloge, reprise
from prospection.verification import qualifier, verifier, verifier_entreprises, verifier_historique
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
        if url.path.endswith("/key-value-store/records/INPUT"):
            return self.runs[url.path.split("/")[1]]["input"]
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
        with self.base:
            self.base.execute("INSERT INTO campagnes_kerix VALUES (?,?,?,?,?,?,?)",
                              (self.campagne, "v1", "rubrique", "{}", "h", "{}", "{}"))
        self.acteur = Acteur()

    def rattacher(self, personnes):
        with self.base:
            self.base.executemany("INSERT INTO decisions VALUES (?,?,?,NULL,NULL)", (
                (self.campagne, identite, json.dumps({"verdict": "correspond", "entreprise": ref,
                                                      "email": adresse}))
                for identite, ref, adresse in personnes))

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

        temoin = "amina@atelier-temoin.example"
        self.rattacher([(p["id"], p["entreprise"], p["email"]) for p in self.jeu["candidats"]]
                       + [("temoin", "K-temoin", temoin)])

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
        self.rattacher((f"personne-{i}", f"K{i}", adresse) for i, adresse in enumerate(adresses))
        self.verifier(self.base, adresses)
        lots = self.acteur.lots
        self.assertCountEqual([len(lot) for lot in lots], [5000, 1])
        self.assertCountEqual([email for lot in lots for email in lot], adresses)

        # Une sélection partielle recoupe les deux fragments du même passage.
        selection = [lot[0] for lot in lots]
        self.verifier(self.reprise, selection)
        self.assertEqual(len(lots), 2, f"Fragments supplémentaires soumis : {lots[2:]}")

    def test_une_adresse_acquise_ne_cree_pas_une_deuxieme_admission(self):
        jeu = arbitrages()["accepte"]
        a, b = jeu["decouverte"][:2]
        b = dict(b, email=a["email"])
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        self.traiter(self.base, profils([a]))
        self.traiter(self.reprise, profils([b]))
        lies = self.base.execute("SELECT identite FROM decisions WHERE twenty_id IS NOT NULL")
        self.assertEqual(list(lies), [(a["id"],)])
        self.assertEqual(self.acteur.lots, [(a["email"],)])

    def test_adresse_ambigue_entre_entreprises(self):
        jeu = arbitrages()["accepte"]
        a = jeu["decouverte"][0]
        b = dict(a, entreprise="K002", id="K002-A")
        libre = self.jeu["candidats"][2]
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        self.traiter(self.base, profils([a, b, libre]))
        self.assertEqual(self.acteur.lots, [(libre["email"],)])
        self.assertEqual(list(self.base.execute("SELECT identite FROM decisions WHERE twenty_id IS NOT NULL")), [])

    def test_une_seule_adresse_par_entreprise_dans_le_meme_fragment(self):
        a, b = arbitrages()["accepte"]["decouverte"][:2]
        libre = self.jeu["candidats"][2]
        self.traiter(self.base, profils([a, b, libre]))
        attendues = {p["entreprise"]: p["email"] for p in (a, libre)}
        self.assertEqual(self.acteur.lots, [tuple(sorted(attendues.values()))])
        entrees = self.reprise.execute("SELECT entreprise, adresse FROM entrees_lots_kerix")
        self.assertEqual(dict(entrees), attendues)

    def test_dataset_tronque_laisse_demarrer_les_membres_libres(self):
        self.verifier_reprise_dataset(json.JSONDecodeError("Dataset tronqué", "[", 1))

    def test_un_run_encore_illisible_laisse_demarrer_les_membres_libres(self):
        self.verifier_reprise_dataset(ConnectionError("Dataset interrompu"))

    def verifier_reprise_dataset(self, incident):
        a, b = self.jeu["candidats"][:2]

        def lire(dataset):
            if dataset == "dataset-1":
                raise incident
            ligne = arbitrages()["accepte"]["verification_1"][0]
            return [dict(ligne, email=b["email"])]

        self.acteur.lire_dataset.side_effect = lire
        with self.assertRaises(type(incident)):
            self.traiter(self.base, profils([a]))
        self.traiter(self.reprise, profils([a, b]))
        self.assertEqual(self.acteur.lots, [(a["email"],), (b["email"],)])
        admis = self.base.execute("SELECT identite FROM decisions WHERE twenty_id IS NOT NULL")
        self.assertEqual(list(admis), [(b["id"],)])

    def test_proposition_kerix_sans_reference_entreprise(self):
        a = self.jeu["candidats"][0].copy()
        del a["entreprise"]
        self.traiter(self.base, profils([a]))
        self.assertEqual(self.acteur.lots, [])

    def test_rattachement_par_adresse_avant_et_apres_reservation(self):
        a, b = self.jeu["candidats"][:2]
        self.rattacher([(a["id"], a["entreprise"], a["email"])])
        self.acteur.apres_demarrage.side_effect = ConnectionError("Réponse perdue")
        with self.assertRaises(ConnectionError):
            self.verifier(self.base, [a["email"]])
        self.acteur.apres_demarrage.side_effect = None
        self.traiter(self.reprise, profils([a, b]))
        self.verifier(self.base, [a["email"], b["email"].upper()])
        self.assertEqual(self.acteur.lots, [(a["email"],), (b["email"],)])
        lignes = self.base.execute("SELECT entreprise, adresse FROM entrees_lots_kerix")
        self.assertCountEqual(lignes, [(p["entreprise"], p["email"]) for p in (a, b)])

    def test_adresses_ambigues_et_inconnues_differees(self):
        self.rattacher([("A", "K1", "a@exemple.ma"), ("B", "K2", "a@exemple.ma"),
                        ("C", "K3", "c@exemple.ma")])
        self.verifier(self.base, ["a@exemple.ma", "inconnue@exemple.ma", "c@exemple.ma"])
        self.assertEqual(self.acteur.lots, [("c@exemple.ma",)])
        self.assertEqual(list(self.base.execute("SELECT entreprise FROM entrees_lots_kerix")), [("K3",)])

    def test_verifier_relit_un_run_historique_sans_rattachement_sur_un_journal_mixte(self):
        campagne = "historique"
        alice, bob = "alice@exemple.ma", "bob@exemple.ma"
        empreinte = hashlib.sha256(f"{alice}\n{bob}".encode()).hexdigest()
        client = self.acteur.client()
        self.acteur.lire_dataset.side_effect = ConnectionError("Dataset interrompu")
        with self.assertRaisesRegex(ConnectionError, "Dataset interrompu"):
            list(client.lignes(self.base, f"{campagne}:{empreinte}", PRIMAIRE, {"emails": [alice, bob]}))

        valide = arbitrages()["accepte"]["verification_1"][0]
        rejet = dict(valide, email=alice, status="invalid", smtp_valid=False)
        accepte = dict(valide, email=bob)
        self.acteur.lire_dataset.side_effect = None
        self.acteur.lire_dataset.return_value = [rejet, accepte]
        self.acteur.lire_dataset.reset_mock()
        self.assertEqual(verifier(client, self.reprise, campagne, [bob.upper(), f" {alice} "]), {
            alice: {"verdict": "rejete", "brut": rejet},
            bob: {"verdict": "accepte", "brut": accepte},
        })
        self.acteur.lire_dataset.assert_called_once_with("dataset-1")
        self.assertEqual(self.acteur.lots, [(alice, bob)])

    def test_relecture_historique_preserve_la_transaction_appelante(self):
        campagne = "historique"
        alice, bob = "alice@exemple.ma", "bob@exemple.ma"
        cle = campagne + ":" + hashlib.sha256(f"{alice}\n{bob}".encode()).hexdigest()
        valide = arbitrages()["accepte"]["verification_1"][0]
        rejet = dict(valide, email=alice, status="invalid", smtp_valid=False)
        accepte = dict(valide, email=bob)
        self.acteur.lire_dataset.return_value = [rejet, accepte]
        client = self.acteur.client()
        list(client.lignes(self.base, cle, PRIMAIRE, {"emails": [alice, bob]}))
        self.acteur.lire_dataset.reset_mock()

        self.base.execute("BEGIN")
        controles = verifier_historique(client, self.base, campagne, [alice, bob])
        self.assertEqual(controles, {
            alice: {"verdict": "rejete", "brut": rejet},
            bob: {"verdict": "accepte", "brut": accepte},
        })
        self.assertTrue(self.base.in_transaction)
        requete = "SELECT adresse FROM entrees_verification_historique WHERE cle=? ORDER BY adresse"
        self.assertEqual(self.base.execute(requete, (cle,)).fetchall(), [(alice,), (bob,)])
        self.assertEqual(self.reprise.execute(requete, (cle,)).fetchall(), [])
        self.base.rollback()
        self.assertEqual(self.base.execute(requete, (cle,)).fetchall(), [])
        self.acteur.lire_dataset.assert_called_once_with("dataset-1")
        self.assertEqual(self.acteur.lots, [(alice, bob)])

    def test_sans_empreinte_exige_profil_unique_preuves_et_campagne(self):
        config = {"identifiant": self.campagne, "brief": {}}
        version = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
        personnes = self.jeu["candidats"][:5]
        with self.base:
            for i, (url, profil) in enumerate(profils(personnes).items()):
                q = qualifier(profil)
                if i == 1:
                    q["preuve_employeur"] = "/poste/inconnu"
                if i == 2:
                    q["email"] = "autre@exemple.ma"
                self.base.execute("INSERT INTO decisions VALUES (?,?,?,?,?)", (
                    self.campagne, url, json.dumps(q), '{"verdict":"accepte"}', "twenty-" + url))
                self.base.execute("INSERT INTO profils VALUES (?,?,?,?)", (
                    "autre-campagne" if i == 3 else version, url, "v1", json.dumps(profil)))
                if i == 4:
                    self.base.execute("INSERT INTO profils VALUES (?,?,?,?)", (
                        version, url, "v2", json.dumps(dict(profil, entreprise="K-autre"))))
        verifier_entreprises(self.acteur.client(), self.base, self.campagne,
                              {p["entreprise"]: p["email"] for p in personnes})
        # Deux entreprises revendiquent l’adresse du dernier profil archivé.
        self.assertEqual(self.acteur.lots, [tuple(sorted(p["email"] for p in personnes[1:4]))])

    def test_sans_rattachement_puis_reprise_par_entreprise(self):
        a = self.jeu["candidats"][0]
        self.assertEqual(self.verifier(self.base, [a["email"]]), {})
        self.assertEqual(self.acteur.lots, [])
        self.traiter(self.reprise, profils([a]))
        self.verifier(self.base, [a["email"]])
        self.assertEqual(self.acteur.lots, [(a["email"],)])

    def test_portee_historique_conservee_pour_les_reprises_par_identifiant(self):
        a = self.jeu["candidats"][0]
        profil = profils([a])[a["id"]]
        config = {"identifiant": self.campagne, "brief": {}, "volume": 25}
        version = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
        with self.base:
            self.base.execute("INSERT INTO profils VALUES (?,?,?,?)", (
                version, a["id"], "v1", json.dumps(profil)))
            self.base.execute("INSERT INTO decisions VALUES (?,?,?,?,?)", (
                self.campagne, a["id"], json.dumps(qualifier(profil)), '{"verdict":"accepte"}', "twenty-A"))
        for db, options in ((self.base, {"version_profils": version}), (self.reprise, {})):
            verifier_entreprises(self.acteur.client(), db, self.campagne,
                                  {a["entreprise"]: a["email"]}, **options)
        self.assertEqual(self.acteur.lots, [])

    def test_reprise_par_profils_reconnait_le_lot_kerix_deja_engage(self):
        autre = "campagne-par-reference"
        a = self.jeu["candidats"][0]
        self.acteur.apres_demarrage.side_effect = ConnectionError("Réponse perdue")
        with self.assertRaises(ConnectionError):
            verifier_entreprises(self.acteur.client(), self.base, autre, {a["entreprise"]: a["email"]})
        self.acteur.apres_demarrage.side_effect = None
        traiter_lot(self.reprise, autre, profils([a]), self.acteur.client(), Mock(), qualifier)
        self.assertEqual(self.acteur.lots, [(a["email"],)])

    def test_lecture_http_interrompue_laisse_demarrer_le_membre_libre(self):
        self.verifier_reprise_dataset(IncompleteRead(b"[", 70))

    def test_conflit_adresse_avec_une_admission_acquise(self):
        jeu = arbitrages()["accepte"]
        a = jeu["decouverte"][0]
        b = dict(a, entreprise="K002", id="K002-A")
        libre = self.jeu["candidats"][2]
        importer = Mock(return_value="twenty-A")
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        for base, groupe in ((self.base, [a]), (self.reprise, [b, libre])):
            traiter_lot(base, self.campagne, profils(groupe), self.acteur.client(), importer, qualifier)
        self.assertEqual(self.acteur.lots, [(a["email"],), (libre["email"],)])
        importer.assert_called_once()
        lies = self.base.execute("SELECT identite, twenty_id FROM decisions WHERE twenty_id IS NOT NULL")
        self.assertEqual(list(lies), [(a["id"], "twenty-A")])

    def test_adresse_connue_avec_un_profil_inexploitable(self):
        a = self.jeu["candidats"][0]
        self.rattacher([(a["id"], a["entreprise"], a["email"])])
        with self.base:
            self.base.execute("INSERT INTO profils VALUES (?,?,?,?)", (
                "collecte", "autre", "v1", json.dumps({"entreprise": "K999", "emails": [{}]})))
        verifier(self.acteur.client(), self.base, self.campagne, [a["email"]], version_profils="collecte")
        self.assertEqual(self.acteur.lots, [(a["email"],)])

    def test_decision_rejetee_preservee_apres_changement_employeur(self):
        a, b = self.jeu["candidats"][:2]
        b = dict(b, id=a["id"])
        valide = arbitrages()["accepte"]["verification_1"][0]
        self.acteur.lire_dataset.side_effect = [
            [dict(valide, email=a["email"], status="invalid", smtp_valid=False)],
            [dict(valide, email=b["email"])]]
        importer = Mock(return_value="twenty-B")
        for base, p in ((self.base, a), (self.reprise, b)):
            traiter_lot(base, self.campagne, profils([p]), self.acteur.client(), importer, qualifier)
        importer.assert_not_called()
        q, v, lien = self.base.execute("SELECT qualification,verification,twenty_id FROM decisions").fetchone()
        self.assertEqual((json.loads(q)["email"], json.loads(v)["verdict"], lien), (a["email"], "rejete", None))

    def test_lien_crm_conditionne_a_la_decision_au_retour_de_l_import(self):
        jeu = arbitrages()["accepte"]
        a = jeu["decouverte"][0]
        self.acteur.lire_dataset.return_value = jeu["verification_1"]

        def importer(url, profil, decision, controle):
            with self.reprise:
                self.reprise.execute("UPDATE decisions SET qualification=? WHERE identite=?",
                                     (json.dumps(dict(decision, profil_sha256="nouvelle-version")), url))
            return "twenty-ancienne-version"

        traiter_lot(self.base, self.campagne, profils([a]), self.acteur.client(), importer, qualifier)
        self.assertEqual(self.reprise.execute("SELECT twenty_id FROM decisions").fetchone(), (None,))

    def test_run_historique_repris_avec_selection_partiellement_recouvrante(self):
        a, b, c = self.jeu["candidats"][:3]
        self.acteur.lire_dataset.side_effect = ConnectionError("Dataset interrompu")
        with self.assertRaises(ConnectionError):
            verifier_historique(self.acteur.client(), self.base, self.campagne, [a["email"], c["email"]])
        self.acteur.lire_dataset.side_effect = None
        verifier_entreprises(self.acteur.client(), self.reprise, self.campagne,
                              {p["entreprise"]: p["email"] for p in (a, b)})
        self.assertEqual(self.acteur.lots, [tuple(sorted((a["email"], c["email"]))), (b["email"],)])
        self.assertEqual(self.acteur.lire_dataset.call_args_list,
                         [call("dataset-1"), call("dataset-1"), call("dataset-2")])

    def test_reprise_run_anterieur_sans_liste_locale_des_adresses(self):
        a, b, c = self.jeu["candidats"][:3]
        adresses = sorted([a["email"], c["email"]])
        cle = self.campagne + ":" + hashlib.sha256("\n".join(adresses).encode()).hexdigest()
        run = self.acteur.appeler(f"acts/{PRIMAIRE}/runs", {"emails": adresses})["data"]
        with self.base:
            self.base.execute("INSERT INTO runs VALUES (?,?,?)", (cle, run["id"], run["defaultDatasetId"]))
        client = self.acteur.client()
        with patch.object(client, "entree_run", wraps=client.entree_run) as relire:
            for selection in ((a, b), (c,)):
                controles = verifier_entreprises(client, self.reprise, self.campagne,
                                                  {p["entreprise"]: p["email"] for p in selection})
                self.assertEqual(set(controles), {p["entreprise"] for p in selection})
            relire.assert_called_once_with(run["id"])
        self.assertEqual(self.acteur.lots, [tuple(adresses), (b["email"],)])
        self.assertEqual(self.acteur.lire_dataset.call_args_list,
                         [call("dataset-1"), call("dataset-2")])

    def test_profil_recu_illisible_laisse_avancer_le_membre_libre(self):
        a, b = self.jeu["candidats"][:2]
        selection = profils([a, b])
        selection[a["id"]]["emails"] = [{}]
        self.traiter(self.base, selection)
        self.assertEqual(self.acteur.lots, [(b["email"],)])

    def test_reprise_import_historique_depuis_le_profil_archive(self):
        a = self.jeu["candidats"][0]
        selection = profils([a])
        identite, profil = next(iter(selection.items()))
        contenu = json.dumps(profil, ensure_ascii=False, sort_keys=True)
        empreinte = hashlib.sha256(contenu.encode()).hexdigest()
        q = dict(qualifier(profil), profil_sha256=empreinte)
        decision = (json.dumps(q), json.dumps({"verdict": "accepte"}))
        with self.base:
            self.base.execute("INSERT INTO profils VALUES (?,?,?,?)", ("v", identite, empreinte, contenu))
            self.base.execute("INSERT INTO decisions VALUES (?,?,?,?,NULL)",
                              (self.campagne, identite, *decision))
        importer = Mock(return_value="twenty-A")
        modifie = {identite: dict(profil, fonction="Nouvelle fonction")}
        traiter_lot(self.reprise, self.campagne, modifie, self.acteur.client(), importer, qualifier,
                    version_profils="v")
        importer.assert_not_called()
        for db in (self.reprise, self.base):
            traiter_lot(db, self.campagne, selection, self.acteur.client(), importer, qualifier,
                        version_profils="v")
        importer.assert_called_once()
        self.assertEqual(self.acteur.lots, [])
        self.assertEqual(self.base.execute("SELECT qualification,verification,twenty_id FROM decisions")
                         .fetchone(), (*decision, "twenty-A"))

    def test_profil_json_nul_a_cote_du_membre_valide(self):
        a = self.jeu["candidats"][0]
        selection = {"absent": None, **profils([a])}
        self.traiter(self.base, selection)
        self.assertEqual(self.acteur.lots, [(a["email"],)])
        self.assertEqual(list(self.base.execute("SELECT identite FROM decisions")), [(a["id"],)])

    def test_recherche_reutilise_une_adresse_archivee_encore_disponible(self):
        a, libre = self.jeu["candidats"][:2]
        selection = {p["entreprise"]: p["source"] for p in (a, libre)}
        with self.base:
            for url, profil in profils([a]).items():
                self.base.execute("INSERT INTO profils VALUES (?,?,?,?)", ("v", url, "1", json.dumps(profil)))
        soumettre = Mock(return_value={})
        executer(self.reprise, self.campagne, "recherche", 2, "acteur", lambda db: selection,
                 50, soumettre, version_profils="v")
        self.assertEqual(soumettre.call_args.args[1], {libre["entreprise"]: libre["source"]})
        self.rattacher([(a["id"], a["entreprise"], a["email"])])
        with self.base:
            self.base.execute("""UPDATE decisions SET verification='{"verdict":"rejete"}'""")
        executer(self.reprise, self.campagne, "recherche", 2, "acteur", lambda db: selection, 50, soumettre)
        self.assertEqual(soumettre.call_args.args[1], {a["entreprise"]: a["source"]})

    def test_historique_incertain_bloque_le_membre_au_passage_suivant(self):
        a, libre = self.jeu["candidats"][:2]
        self.acteur.apres_demarrage.side_effect = ConnectionError("réponse perdue")
        with self.assertRaises(ConnectionError):
            verifier_historique(self.acteur.client(), self.base, self.campagne, [a["email"]])
        selection = {p["entreprise"]: p["email"] for p in (a, libre)}
        soumettre = Mock(return_value={})
        for famille, passage in (("verification", 2), ("serp", 1)):
            executer(self.reprise, self.campagne, famille, passage, "acteur", lambda db: selection, 50, soumettre)
            self.assertEqual(soumettre.call_args.args[1], {libre["entreprise"]: libre["email"]})
            selection[a["entreprise"]] = "autre@exemple.ma"

    def test_ancien_verdict_ne_libere_pas_un_autre_run_historique(self):
        alice, bob = "alice@atelier.ma", "bob@autre.ma"
        self.rattacher([("Alice", "K1", alice)])
        client = self.acteur.client()
        ancien = verifier_historique(client, self.base, self.campagne, [alice])[alice]
        self.assertEqual(ancien["verdict"], "attente_technique")
        with self.base:
            self.base.execute("UPDATE decisions SET verification=? WHERE identite='Alice'", (json.dumps(ancien),))
        self.acteur.lire_dataset.side_effect = ConnectionError("lecture interrompue")
        with self.assertRaisesRegex(ConnectionError, "lecture interrompue"):
            verifier_historique(client, self.base, self.campagne, [alice, bob])

        valide = dict(arbitrages()["accepte"]["verification_1"][0], email=alice)
        self.acteur.lire_dataset.side_effect = {"dataset-1": [], "dataset-2": [valide]}.__getitem__
        soumettre = Mock(return_value={})
        selection = {"K1": "atelier.ma", "K3": "libre.ma"}
        executer(self.reprise, self.campagne, "recherche", 2, "acteur-recherche",
                 lambda db: selection, 50, soumettre)
        soumettre.assert_called_once()
        self.assertEqual(soumettre.call_args.args[1], {"K3": "libre.ma"})

        controle = verifier_entreprises(client, self.reprise, self.campagne, {"K1": alice})
        self.assertEqual(controle, {"K1": {"verdict": "accepte", "brut": valide}})
        self.assertEqual(self.acteur.lots, [(alice,), (alice, bob)])

    def test_run_historique_repris_malgre_le_changement_d_adresse(self):
        a, b = arbitrages()["accepte"]["decouverte"][:2]
        libre = self.jeu["candidats"][1]
        self.rattacher([(a["id"], a["entreprise"], a["email"])])
        self.acteur.lire_dataset.side_effect = ConnectionError("lecture interrompue")
        with self.assertRaises(ConnectionError):
            verifier_historique(self.acteur.client(), self.base, self.campagne, [a["email"]])
        self.acteur.lire_dataset.side_effect = None
        controles = verifier_entreprises(self.acteur.client(), self.reprise, self.campagne,
                                         {p["entreprise"]: p["email"] for p in (b, libre)})
        self.assertNotIn(b["entreprise"], controles)
        self.assertEqual(self.acteur.lots, [(a["email"],), (libre["email"],)])
        self.assertEqual(self.acteur.lire_dataset.call_args_list,
                         [call("dataset-1"), call("dataset-1"), call("dataset-2")])

    def test_reprise_import_independante_de_l_ordre_des_candidats(self):
        jeu = arbitrages()["accepte"]
        a, b = jeu["decouverte"][:2]
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        with self.assertRaises(ConnectionError):
            traiter_lot(self.base, self.campagne, profils([a]), self.acteur.client(),
                        Mock(side_effect=ConnectionError), qualifier)
        importer = Mock(return_value="twenty-A")
        for db in (self.reprise, self.base):
            traiter_lot(db, self.campagne, profils([b, a]), self.acteur.client(), importer, qualifier)
        importer.assert_called_once()
        self.assertEqual(importer.call_args.args[:2], (a["id"], profils([a])[a["id"]]))
        self.assertEqual(self.acteur.lots, [(a["email"],)])
        self.assertEqual(list(self.base.execute("SELECT identite, twenty_id FROM decisions")), [(a["id"], "twenty-A")])

    def test_secondaire_reconnait_une_empreinte_de_run_sans_entrees(self):
        a, b = arbitrages()["accepte"]["decouverte"][:2]
        libre = self.jeu["candidats"][1]
        self.rattacher([(a["id"], a["entreprise"], a["email"])])
        cle = self.campagne + ":" + hashlib.sha256(a["email"].encode()).hexdigest()
        with self.base:
            self.base.execute("INSERT INTO runs VALUES (?,?,?)", (cle, "run-ancien", "dataset-ancien"))
        soumettre = Mock(return_value={})
        selection = {p["entreprise"]: p["email"] for p in (b, libre)}
        executer(self.reprise, self.campagne, "verification", 2, "secondaire", lambda db: selection, 50, soumettre)
        self.assertEqual(soumettre.call_args.args[1], {libre["entreprise"]: libre["email"]})
        self.assertEqual(self.base.execute("SELECT adresse, entreprise FROM entrees_verification_historique")
                         .fetchall(), [(a["email"], a["entreprise"])])

    def test_reprise_entre_le_verdict_du_lot_et_la_decision(self):
        jeu = arbitrages()["accepte"]
        a, b = jeu["decouverte"][:2]
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        verifier_entreprises(self.acteur.client(), self.base, self.campagne, {a["entreprise"]: a["email"]})
        importer = Mock(return_value="twenty-A")
        for db in (self.reprise, self.base):
            traiter_lot(db, self.campagne, profils([b, a]), self.acteur.client(), importer, qualifier)
        importer.assert_called_once()
        self.assertEqual(importer.call_args.args[0], a["id"])
        self.assertEqual(self.acteur.lots, [(a["email"],)])

    def test_import_reserve_avant_deux_reprises_concurrentes(self):
        jeu = arbitrages()["accepte"]
        a = jeu["decouverte"][0]
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        selection = profils([a])
        with self.assertRaises(ConnectionError):
            traiter_lot(self.base, self.campagne, selection, self.acteur.client(),
                        Mock(side_effect=ConnectionError), qualifier)
        concurrent = Mock(return_value="twenty-doublon")

        def importer(*args):
            self.assertEqual(self.reprise.execute("SELECT etat FROM imports_kerix").fetchall(), [("reserve",)])
            traiter_lot(self.reprise, self.campagne, selection, self.acteur.client(), concurrent, qualifier)
            return "twenty-A"

        traiter_lot(self.base, self.campagne, selection, self.acteur.client(), importer, qualifier)
        traiter_lot(self.reprise, self.campagne, selection, self.acteur.client(), concurrent, qualifier)
        concurrent.assert_not_called()
        self.assertEqual(self.reprise.execute("SELECT twenty_id FROM decisions").fetchall(), [("twenty-A",)])
        self.assertEqual(self.acteur.lots, [(a["email"],)])

    def test_recu_twenty_retrouve_apres_arret_du_processus(self):
        from prospection.twenty import ImportTwenty

        jeu = arbitrages()["accepte"]
        a = jeu["decouverte"][0]
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        url = "https://www.linkedin.com/in/test"
        selection = {url: dict(profils([a])[a["id"]], linkedinUrl=url)}
        personne = {"id": "twenty-A", "linkedinLink": {"primaryLinkUrl": url}, "emails": {}}

        def api(methode, ressource, **options):
            if methode == "GET" and ressource == "people":
                return {"pageInfo": {"hasNextPage": False}, "data": {"people": [personne]}}
            if methode == "PATCH" and ressource == "people/twenty-A":
                personne.update(options["json"])
                raise SystemExit("Arrêt après écriture distante")
            self.fail((methode, ressource))

        appels = Mock(side_effect=api)
        with self.assertRaises(SystemExit):
            traiter_lot(self.base, self.campagne, selection, self.acteur.client(), ImportTwenty(appels), qualifier)
        traiter_lot(self.reprise, self.campagne, selection, self.acteur.client(), ImportTwenty(appels), qualifier)
        self.assertEqual([c.args for c in appels.call_args_list],
                         [("GET", "people"), ("PATCH", "people/twenty-A"), ("GET", "people")])
        self.assertEqual(self.base.execute("SELECT twenty_id FROM decisions").fetchone(), ("twenty-A",))
        self.assertEqual(self.acteur.lots, [(a["email"],)])

    def test_adresse_ambigue_laisse_les_deux_entreprises_rechercher(self):
        a, b = self.jeu["candidats"][:2]
        b = dict(b, email=a["email"], source=a["source"])
        self.traiter(self.base, profils([a, b]))
        self.assertEqual(self.acteur.lots, [])
        selection = {p["entreprise"]: p["id"] for p in (a, b)}
        soumettre = Mock(return_value={})
        executer(self.reprise, self.campagne, "recherche", 2, "acteur", lambda db: selection, 50, soumettre)
        soumettre.assert_called_once()
        self.assertEqual(soumettre.call_args.args[1], selection)

    def test_un_candidat_non_retenu_peut_rendre_une_adresse_ambigue(self):
        jeu = arbitrages()["accepte"]
        a, b = jeu["decouverte"][:2]
        copie = dict(a, entreprise="K002", id="K002-A")
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        importer = Mock()
        traiter_lot(self.base, self.campagne, profils([b, a, copie]), self.acteur.client(), importer, qualifier)
        self.assertEqual(self.acteur.lots, [(b["email"],)])
        importer.assert_not_called()

    def test_import_depuis_la_decision_acquise_sans_requalification(self):
        jeu = arbitrages()["accepte"]
        a = jeu["decouverte"][0]
        selection = profils([a])
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        with self.assertRaises(ConnectionError):
            traiter_lot(self.base, self.campagne, selection, self.acteur.client(),
                        Mock(side_effect=ConnectionError), qualifier)
        indisponible = Mock(side_effect=RuntimeError("Codex indisponible"))
        importer = Mock(return_value="twenty-A")
        for db in (self.reprise, self.base):
            traiter_lot(db, self.campagne, selection, self.acteur.client(), importer, indisponible)
        indisponible.assert_not_called()
        importer.assert_called_once()
        self.assertEqual(self.base.execute("SELECT identite, twenty_id FROM decisions").fetchall(),
                         [(a["id"], "twenty-A")])
        self.assertEqual(self.acteur.lots, [(a["email"],)])

    def test_observation_positive_devenue_ambigue_laisse_rechercher(self):
        jeu = arbitrages()["accepte"]
        a = jeu["decouverte"][0]
        copie = dict(a, entreprise="K002", id="K002-A")
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        verifier_entreprises(self.acteur.client(), self.base, self.campagne, {a["entreprise"]: a["email"]})
        importer = Mock()
        traiter_lot(self.reprise, self.campagne, profils([a, copie]), self.acteur.client(), importer, qualifier)
        importer.assert_not_called()
        selection = {p["entreprise"]: p["id"] for p in (a, copie)}
        recherche = Mock(return_value={})
        executer(self.base, self.campagne, "recherche", 2, "acteur", lambda db: selection, 50, recherche)
        recherche.assert_called_once()
        self.assertEqual(recherche.call_args.args[1], selection)
        self.assertEqual(self.base.execute("""SELECT json_extract(resultat,'$.verdict') FROM entrees_lots_kerix
            WHERE famille='verification'""").fetchall(), [("accepte",)])

    def test_seule_une_adresse_archivee_nominative_dispense_de_recherche(self):
        service, inconnu, personne = self.jeu["candidats"][:3]
        archives = profils([service, inconnu, personne])
        for p, alias in ((service, "contact"), (inconnu, "atelier")):
            archives[p["id"]]["emails"][0]["email"] = alias + "@" + p["email"].split("@")[1]
        with self.base:
            self.base.executemany("INSERT INTO profils VALUES ('v', ?, '1', ?)",
                                  ((url, json.dumps(p)) for url, p in archives.items()))
        selection = {p["entreprise"]: p["id"] for p in (service, inconnu, personne)}
        recherche = Mock(return_value={})
        executer(self.reprise, self.campagne, "recherche", 2, "acteur", lambda db: selection,
                 50, recherche, version_profils="v")
        self.assertEqual(recherche.call_args.args[1], {p["entreprise"]: p["id"] for p in (service, inconnu)})

    def test_reprise_import_exact_avant_qualification_des_autres_membres(self):
        jeu = arbitrages()["accepte"]
        a, repli = jeu["decouverte"][:2]
        libre = self.jeu["candidats"][1]
        selection = profils([repli, libre, a])
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        with self.assertRaises(ConnectionError):
            traiter_lot(self.base, self.campagne, profils([a]), self.acteur.client(),
                        Mock(side_effect=ConnectionError), qualifier)
        importer = Mock(return_value="twenty-A")

        def indisponible(profil):
            self.assertEqual(profil["id"], libre["id"])
            self.assertEqual(self.base.execute("SELECT twenty_id FROM decisions WHERE identite=?",
                                               (a["id"],)).fetchone(), ("twenty-A",))
            raise RuntimeError("Codex indisponible")

        for db in (self.reprise, self.base):
            traiter_lot(db, self.campagne, selection, self.acteur.client(), importer, indisponible)
        importer.assert_called_once()
        self.assertEqual(importer.call_args.args[0], a["id"])
        self.assertEqual(self.acteur.lots, [(a["email"],)])

    def test_reprise_import_avec_nouvelle_revendication_malgre_panne_codex(self):
        jeu = arbitrages()["accepte"]
        a = jeu["decouverte"][0]
        copie = dict(a, entreprise="K002", id="K002-A")
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        with self.assertRaises(ConnectionError):
            traiter_lot(self.base, self.campagne, profils([a]), self.acteur.client(),
                        Mock(side_effect=ConnectionError), qualifier)
        importer = Mock()
        traiter_lot(self.reprise, self.campagne, profils([a, copie]), self.acteur.client(),
                    importer, Mock(side_effect=RuntimeError("Codex indisponible")))
        importer.assert_not_called()
        self.assertEqual(self.base.execute("SELECT twenty_id FROM decisions WHERE identite=?",
                                           (a["id"],)).fetchone(), (None,))
        self.assertEqual(self.acteur.lots, [(a["email"],)])

    def test_deux_identites_de_la_meme_entreprise_laissent_rechercher_dans_les_deux_ordres(self):
        jeu = arbitrages()["accepte"]
        a, b = jeu["decouverte"][:2]
        b = dict(b, email=a["email"])
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        for numero, ordre in enumerate(([a, b], [b, a])):
            with self.subTest(ordre=[p["id"] for p in ordre]):
                campagne = f"ordre-{numero}"
                importer = Mock()
                traiter_lot(self.base, campagne, profils(ordre), self.acteur.client(), importer, qualifier, kerix=True)
                self.assertEqual(self.acteur.lots, [])
                importer.assert_not_called()
                selection = {a["entreprise"]: "domaine"}
                rechercher = Mock(return_value={})
                executer(self.reprise, campagne, "recherche", 2, "acteur", lambda db: selection, 10, rechercher)
                rechercher.assert_called_once()
                self.assertEqual(rechercher.call_args.args[1], selection)

    def test_conflit_de_personnes_apres_application_du_verdict(self):
        jeu = arbitrages()["accepte"]
        a, b = jeu["decouverte"][:2]
        b = dict(b, email=a["email"])
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        verifier_entreprises(self.acteur.client(), self.base, self.campagne, {a["entreprise"]: a["email"]})
        importer = Mock()
        for candidats in ([b, a], [b]):
            traiter_lot(self.reprise, self.campagne, profils(candidats), self.acteur.client(), importer, qualifier)
        importer.assert_not_called()
        self.assertEqual(self.acteur.lots, [(a["email"],)])
        recherche = Mock(return_value={})
        selection = {a["entreprise"]: "domaine"}
        executer(self.base, self.campagne, "recherche", 2, "acteur", lambda db: selection, 50, recherche)
        self.assertEqual(recherche.call_args.args[1], selection)
        self.assertEqual(self.base.execute("""SELECT json_extract(resultat,'$.verdict') FROM entrees_lots_kerix
            WHERE famille='verification'""").fetchall(), [("accepte",)])

    def test_repli_qualifie_preserve_apres_conflit_sur_admission_en_attente(self):
        jeu = arbitrages()["accepte"]
        a, b = jeu["decouverte"][:2]
        autre = dict(a, id="K001-C", nom="Leila Rami")
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        with self.assertRaises(ConnectionError):
            traiter_lot(self.base, self.campagne, profils([a]), self.acteur.client(),
                        Mock(side_effect=ConnectionError), qualifier)
        importer = Mock()
        traiter_lot(self.reprise, self.campagne, profils([a, autre, b]), self.acteur.client(), importer, qualifier)
        importer.assert_not_called()
        ref = a["entreprise"]
        recherche = Mock()
        executer(self.base, self.campagne, "recherche", 2, "acteur", lambda db: {ref: "profil"}, 50, recherche)
        recherche.assert_not_called()
        self.assertEqual(self.base.execute("""SELECT json_extract(verification,'$.verdict'), twenty_id
            FROM decisions WHERE identite=?""", (a["id"],)).fetchone(), ("accepte", None))
        secondaire = Mock(return_value={})
        executer(self.base, self.campagne, "verification", 2, "secondaire",
                 lambda db: {ref: b["email"]}, 50, secondaire)
        secondaire.assert_called_once()
        self.assertEqual(secondaire.call_args.args[1], {ref: b["email"]})

    def test_relecture_par_adresse_de_deux_personnes_du_meme_run_historique(self):
        alice, bob = "alice@exemple.ma", "bob@exemple.ma"
        self.rattacher([("Alice", "K1", alice), ("Bob", "K1", bob)])
        self.acteur.lire_dataset.side_effect = ConnectionError("lecture interrompue")
        with self.assertRaises(ConnectionError):
            verifier_historique(self.acteur.client(), self.base, self.campagne, [alice, bob])
        self.acteur.lire_dataset.reset_mock(side_effect=True)
        valide = arbitrages()["accepte"]["verification_1"][0]
        self.acteur.lire_dataset.return_value = [dict(valide, email=bob, status="invalid", smtp_valid=False),
                                                 dict(valide, email=alice)]
        controle = verifier_entreprises(self.acteur.client(), self.reprise, self.campagne, {"K1": alice})
        self.acteur.lire_dataset.assert_called_once_with("dataset-1")
        self.assertEqual((controle["K1"]["verdict"], controle["K1"]["brut"]["email"]), ("accepte", alice))
        self.assertEqual(self.acteur.lots, [(alice, bob)])

    def test_rejet_puis_acceptation_dans_un_seul_run_historique(self):
        self.verifier_deux_verdicts_historiques()

    def test_relecture_des_runs_historiques_qui_se_recouvrent(self):
        alice, bob, carole = ("alice@exemple.ma", "bob@exemple.ma", "carole@exemple.ma")
        valide = arbitrages()["accepte"]["verification_1"][0]
        for statut_1, statut_2, attendu in (
            ("valid", "valid", "accepte"),
            ("invalid", "invalid", "rejete"),
            ("valid", "invalid", "rejete"),
        ):
            with self.subTest(statuts=(statut_1, statut_2)):
                campagne = f"{self.campagne}-{statut_1}-{statut_2}"
                groupes = ((alice, bob), (bob, carole))
                premier = len(self.acteur.lots) + 1
                datasets = {}
                for numero, (groupe, statut) in enumerate(zip(groupes, (statut_1, statut_2)), premier):
                    self.acteur.lire_dataset.side_effect = ConnectionError("lecture interrompue")
                    with self.assertRaises(ConnectionError):
                        verifier_historique(self.acteur.client(), self.base, campagne, groupe)
                    datasets[f"dataset-{numero}"] = [
                        dict(valide, email=adresse, status=statut, smtp_valid=statut == "valid",
                             preuve_individuelle={"email": adresse, "lecture": numero})
                        for adresse in groupe
                    ]

                self.acteur.lire_dataset.reset_mock()
                self.acteur.lire_dataset.side_effect = datasets.__getitem__
                for _ in range(2):
                    controles = verifier_entreprises(self.acteur.client(), self.reprise, campagne, {"K1": bob})
                    with self.subTest(relecture=_):
                        self.assertEqual(controles.get("K1", {}).get("verdict"), attendu)
                        if statut_1 == statut_2:
                            self.assertEqual(controles["K1"]["brut"]["email"], bob)
                        else:
                            self.assertEqual(controles["K1"]["motif"], "verdicts_contradictoires")
                self.assertCountEqual([appel.args[0] for appel in self.acteur.lire_dataset.call_args_list], datasets)
                self.assertEqual(self.acteur.lots[premier - 1:], list(groupes))
                self.assertCountEqual(
                    [(dataset, adresse, json.loads(resultat)["brut"]) for dataset, adresse, resultat
                     in self.base.execute("""SELECT r.dataset, h.adresse, h.resultat
                        FROM entrees_verification_historique h JOIN runs r ON r.cle=h.cle
                        WHERE h.campagne=? AND h.resultat IS NOT NULL""", (campagne,))],
                    [(dataset, ligne["email"], ligne) for dataset, lignes in datasets.items() for ligne in lignes],
                )

    def test_rejet_deja_inscrit_avant_la_relecture_du_run_historique(self):
        self.verifier_deux_verdicts_historiques(rejet_inscrit=True)

    def test_rattachement_de_bob_apres_la_relecture_du_run_historique(self):
        self.verifier_deux_verdicts_historiques(rattachement_tardif=True)

    def verifier_deux_verdicts_historiques(self, rejet_inscrit=False, rattachement_tardif=False):
        alice, bob = "alice@exemple.ma", "bob@exemple.ma"
        self.rattacher([("Alice", "K1", alice)])
        if not rattachement_tardif:
            self.rattacher([("Bob", "K1", bob)])
        self.acteur.lire_dataset.side_effect = ConnectionError("lecture interrompue")
        with self.assertRaises(ConnectionError):
            verifier_historique(self.acteur.client(), self.base, self.campagne, [alice, bob])
        self.acteur.lire_dataset.reset_mock(side_effect=True)
        valide = arbitrages()["accepte"]["verification_1"][0]
        self.acteur.lire_dataset.return_value = [
            dict(valide, email=bob, preuve_individuelle={"email": bob, "smtp": "250 OK"}),
            dict(valide, email=alice, status="invalid", smtp_valid=False),
        ]
        if rejet_inscrit:
            controle = {"verdict": "rejete", "brut": self.acteur.lire_dataset.return_value[1]}
            with self.base:
                self.base.execute("UPDATE decisions SET verification=? WHERE campagne=? AND identite=?",
                                  (json.dumps(controle), self.campagne, "Alice"))
        for adresse, attendu in ((alice, "rejete"), (bob, "accepte")):
            if adresse == bob and rattachement_tardif:
                self.rattacher([("Bob", "K1", bob)])
            controles = verifier_entreprises(self.acteur.client(), self.reprise, self.campagne, {"K1": adresse})
            self.assertIn("K1", controles)
            self.assertEqual((controles["K1"]["verdict"], controles["K1"]["brut"]["email"]), (attendu, adresse))
        secondaire = Mock()
        controles = executer(self.base, self.campagne, "verification", 2, "secondaire",
                             lambda db: {"K1": bob}, 50, secondaire)
        self.assertEqual(controles["K1"]["verdict"], "accepte")
        secondaire.assert_not_called()
        self.assertEqual(self.acteur.lots, [(alice, bob)])
        self.acteur.lire_dataset.assert_called_once_with("dataset-1")

    def test_reprise_par_profils_retrouve_le_verdict_historique_de_bob(self):
        jeu = arbitrages()["accepte"]
        a, b = jeu["decouverte"][:2]
        valide = jeu["verification_1"][0]
        self.acteur.lire_dataset.return_value = [
            dict(valide, email=a["email"], status="invalid", smtp_valid=False),
            dict(valide, email=b["email"], preuve_individuelle={"email": b["email"], "smtp": "250 OK"}),
        ]
        verifier_historique(self.acteur.client(), self.base, self.campagne, [a["email"], b["email"]])
        verifier_entreprises(self.acteur.client(), self.reprise, self.campagne, {a["entreprise"]: a["email"]})
        importer = Mock(return_value="twenty-B")
        traiter_lot(self.base, self.campagne, profils([a, b]), self.acteur.client(), importer, qualifier)
        importer.assert_called_once()
        self.assertEqual(importer.call_args.args[0], b["id"])
        self.assertEqual(len(self.acteur.lots), 1)

    def test_relecture_adresse_univoque_avec_une_autre_adresse_ambigue_du_run(self):
        alice, bob = "alice@exemple.ma", "bob@exemple.ma"
        self.rattacher([("Alice", "K1", alice), ("Homonyme", "K2", alice), ("Bob", "K1", bob)])
        valide = arbitrages()["accepte"]["verification_1"][0]
        self.acteur.lire_dataset.return_value = [dict(valide, email=a) for a in (alice, bob)]
        verifier_historique(self.acteur.client(), self.base, self.campagne, [alice, bob])
        controle = verifier_entreprises(self.acteur.client(), self.reprise, self.campagne, {"K1": bob})
        self.assertEqual(controle.get("K1", {}).get("verdict"), "accepte")
        self.assertEqual(verifier_entreprises(self.acteur.client(), self.reprise, self.campagne, {"K1": alice}), {})
        self.assertEqual(self.acteur.lots, [(alice, bob)])

    def test_second_passage_relit_le_run_primaire_avant_de_reserver(self):
        alice, bob = "alice@exemple.ma", "bob@exemple.ma"
        self.rattacher([("Alice", "K1", alice), ("Bob", "K1", bob)])
        valide = arbitrages()["accepte"]["verification_1"][0]
        self.acteur.lire_dataset.return_value = [
            dict(valide, email=alice, status="invalid", smtp_valid=False),
            dict(valide, email=bob, preuve_individuelle={"email": bob, "smtp": "250 OK"}),
        ]
        observations = verifier_historique(self.acteur.client(), self.base, self.campagne, [alice, bob])
        with self.base:
            self.base.execute("UPDATE decisions SET verification=? WHERE campagne=? AND identite=?",
                              (json.dumps(observations[alice]), self.campagne, "Alice"))
        cle, = self.base.execute("SELECT cle FROM runs").fetchone()
        lire = Mock(return_value=observations)
        soumettre = Mock(return_value={})
        controles = executer(self.reprise, self.campagne, "verification", 2, "secondaire",
                             lambda db: {"K1": bob}, 50, soumettre, lire_historique=lire)
        self.assertEqual(controles.get("K1"), observations[bob])
        self.assertEqual(lire.call_args.args[0], cle)
        self.assertCountEqual(lire.call_args.args[1], [alice, bob])
        soumettre.assert_not_called()
        self.assertEqual(self.acteur.lots, [(alice, bob)])

    def test_admission_confirmee_exclue_des_depenses_apres_conflit_adresse(self):
        jeu = arbitrages()["accepte"]
        a, b = jeu["decouverte"][:2]
        self.acteur.lire_dataset.return_value = jeu["verification_1"]
        self.traiter(self.base, profils([a]))
        self.traiter(self.reprise, profils([dict(a, entreprise="K-autre", id="autre")]))
        for famille, passage in (("verification", 2), ("recherche", 2), ("serp", 1)):
            with self.subTest(famille=famille):
                soumettre = Mock(return_value={})
                libre = {"K-libre": "emma@libre.ma"}
                executer(self.reprise, self.campagne, famille, passage, "acteur",
                         lambda db: {a["entreprise"]: b["email"], **libre}, 50, soumettre)
                self.assertEqual(soumettre.call_args.args[1], libre)

    def test_relecture_native_du_primaire_interrompu_depuis_le_secondaire(self):
        a = self.jeu["candidats"][0]
        selection = {a["entreprise"]: a["email"]}
        self.acteur.lire_dataset.side_effect = ConnectionError("panne avant le verdict")
        with self.assertRaises(ConnectionError):
            verifier_entreprises(self.acteur.client(), self.base, self.campagne, selection)
        resultat = {"verdict": "accepte", "brut": {"email": a["email"]}}
        lire = Mock(return_value={a["email"]: resultat})
        payer = Mock(return_value={})
        for passage in (2, 1):
            controles = executer(self.reprise, self.campagne, "verification", passage, "secondaire",
                                 lambda db: selection, 50, payer, lire_historique=lire)
            self.assertEqual(controles, {a["entreprise"]: resultat})
        lire.assert_called_once()
        payer.assert_not_called()
        self.assertEqual(self.acteur.lots, [(a["email"],)])

    def test_verdicts_natifs_relus_dans_les_deux_ordres(self):
        alice, bob = "alice@exemple.ma", "bob@exemple.ma"
        for index, ordre in enumerate(((alice, bob), (bob, alice))):
            campagne = f"relecture-native-{index}"
            def reserver(adresse, passage, acteur, fournisseur):
                return executer(self.reprise, campagne, "verification", passage, acteur,
                                lambda db: {"K1": adresse}, 50, fournisseur)
            verifier = Mock(side_effect=lambda lot, membres: {
                "K1": {"verdict": "rejete", "brut": {"email": membres["K1"]}}})
            for passage, adresse in enumerate(ordre, 1):
                reserver(adresse, passage, "acteur", verifier)
            for passage in (2, 1):
                for adresse in reversed(ordre):
                    with self.subTest(ordre=ordre, passage=passage, adresse=adresse):
                        obtenu = reserver(adresse, passage, "autre", verifier)
                        self.assertEqual(obtenu, {"K1": {"verdict": "rejete", "brut": {"email": adresse}}})
            self.assertEqual(verifier.call_count, 2)
