"""Contrat de migration du journal SQLite à l'initialisation du service."""

import hashlib
import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from prospection.graphe import charger, empreinte
from prospection.verification import qualifier
from prospection.worker import initialiser


# Format sur disque antérieur à Kerix, indépendant des futurs initialiseurs.
SCHEMA_HISTORIQUE = """
CREATE TABLE runs(cle TEXT PRIMARY KEY, run TEXT, dataset TEXT);
CREATE TABLE profils(campagne TEXT, url TEXT, version TEXT, contenu TEXT,
                     PRIMARY KEY(campagne, url, version));
CREATE TABLE decisions(campagne TEXT, identite TEXT, qualification TEXT,
                       verification TEXT, twenty_id TEXT, PRIMARY KEY(campagne, identite));
CREATE TABLE simulations(cle TEXT PRIMARY KEY, contenu TEXT);
CREATE TABLE creneaux(campagne TEXT, slot TEXT, PRIMARY KEY(campagne, slot));
CREATE TABLE expeditions(campagne TEXT, personne TEXT, adresse TEXT, charge TEXT,
                         etat TEXT, recu TEXT, date TEXT,
                         PRIMARY KEY(campagne, personne), UNIQUE(campagne, adresse));
"""

COLONNES_HISTORIQUES = {
    "runs": "cle, run, dataset",
    "profils": "campagne, url, version, contenu",
    "decisions": "campagne, identite, qualification, verification, twenty_id",
    "simulations": "cle, contenu",
    "creneaux": "campagne, slot",
    "expeditions": "campagne, personne, adresse, charge, etat, recu, date",
}


def journal_historique(base):
    base.executescript(SCHEMA_HISTORIQUE)
    campagne = "industrie"
    config = json.dumps({"brief": {"raison": "Suivi de production"}, "identifiant": campagne},
                        sort_keys=True)
    version_campagne = hashlib.sha256(config.encode()).hexdigest()
    base.execute("INSERT INTO runs VALUES (?, ?, ?)",
                 (version_campagne + ":decouverte", "run-17", "dataset-19"))
    slot = "2026-11-25/0"
    base.execute("INSERT INTO creneaux VALUES (?, ?)", (campagne, slot))
    for nom, etat in [("amina", "incertain"), ("omar", "confirme"), ("leila", "synchronise")]:
        personne = "twenty-" + nom
        alias = "https://www.linkedin.com/in/" + nom
        adresse = nom + "@atelier.example"
        profil = {"linkedinUrl": alias, "emails": [{"email": adresse}],
                  "currentPosition": [{"companyName": "Atelier"}]}
        contenu = json.dumps(profil, sort_keys=True)
        version = hashlib.sha256(contenu.encode()).hexdigest()
        qualification = {"verdict": "correspond", "email": adresse, "profil_sha256": version,
                         "preuve_adresse": "/emails/0/email", "preuve_employeur": "/currentPosition/0"}
        verification = {"verdict": "accepte", "brut": {"email": adresse}}
        base.execute("INSERT INTO profils VALUES (?, ?, ?, ?)",
                     (version_campagne, alias, version, contenu))
        base.execute("INSERT INTO decisions VALUES (?, ?, ?, ?, ?)",
                     (campagne, alias, json.dumps(qualification), json.dumps(verification), personne))
        entree = {"twenty_id": personne, "profil_version": version, "identite": alias}
        cle = hashlib.sha256(json.dumps(entree, sort_keys=True).encode()).hexdigest()
        brouillon = {"objet": "Production", "corps": "Bonjour " + nom}
        simulation = json.dumps({"entree": entree, "brouillon": brouillon, "version": 1,
                                 "revue": {"verdict": "approuve", "version": 1}}, sort_keys=True)
        base.execute("INSERT INTO simulations VALUES (?, ?)", (cle, simulation))
        charge = json.dumps({**brouillon, "campagne": campagne, "personne": personne,
                             "adresse": adresse, "version": 1,
                             "empreinte": hashlib.sha256(simulation.encode()).hexdigest()})
        recu = date = None
        if etat != "incertain":
            recu = json.dumps({"success": True, "messageId": nom + "@transport.example"})
            date = "2026-11-25T07:01:00+00:00"
        base.execute("INSERT INTO expeditions VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (campagne, personne, adresse, charge, etat, recu, date))


def historique(base):
    return {table: sorted(base.execute(f"SELECT {colonnes} FROM {table}"))
            for table, colonnes in COLONNES_HISTORIQUES.items()}


class MigrationKerix(unittest.TestCase):
    def test_charger_admission_historique_sans_empreinte_pour_boite_de_service(self):
        config = {"identifiant": "historique", "brief": {}}
        version = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
        profil = {"emails": [{"email": "direction@atelier.ma"}],
                  "currentPosition": [{"company": {"website": "atelier.ma"}}]}
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(SCHEMA_HISTORIQUE)
            db.execute("INSERT INTO profils VALUES (?,?,?,?)", (version, "direction", "1", json.dumps(profil)))
            db.execute("INSERT INTO decisions VALUES (?,?,?,?,?)", ("historique", "direction",
                       json.dumps(qualifier(profil)), '{"verdict":"accepte"}', "twenty-direction"))
            entree = charger(db, config, "direction")
            self.assertEqual((entree["twenty_id"], entree["profil"]), ("twenty-direction", profil))

    def setUp(self):
        dossier = TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.chemin = Path(dossier.name) / "journal.sqlite"

    def verifier_deux_passages(self, attendu=None):
        instantanes = []
        for passage in (1, 2):
            with closing(sqlite3.connect(self.chemin)) as base, base:
                initialiser(base)
            with closing(sqlite3.connect(self.chemin)) as lecture:
                if attendu is not None:
                    with self.subTest(passage=passage, controle="données historiques"):
                        self.assertEqual(historique(lecture), attendu)
                version, = lecture.execute("PRAGMA user_version").fetchone()
                tables = {nom for nom, in lecture.execute(
                    "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT GLOB 'sqlite_*'")}
                with self.subTest(passage=passage, controle="six tables historiques"):
                    self.assertTrue(COLONNES_HISTORIQUES.keys() <= tables)
                instantanes.append((version, sorted(lecture.iterdump())))
                with self.subTest(passage=passage, controle="version de migration"):
                    self.assertGreater(version, 0, "Le journal ouvert est encore à sa version historique 0")
                with self.subTest(passage=passage, controle="schéma additif"):
                    self.assertTrue(tables.difference(COLONNES_HISTORIQUES),
                                    f"Aucune structure Kerix créée. Tables présentes : {sorted(tables)}")
        self.assertEqual(instantanes[1], instantanes[0], "Le rejeu a modifié le journal migré")

    def test_base_vide(self):
        self.verifier_deux_passages()

    def test_journal_historique(self):
        with closing(sqlite3.connect(self.chemin)) as base, base:
            journal_historique(base)
            attendu = historique(base)
        self.verifier_deux_passages(attendu)

    def test_configuration_de_la_campagne_apres_reouverture(self):
        brief = {"offre": "Étude d’atelier", "langue": "français"}
        recherche = {"recherche_browsentic": False}
        creneau = {"fuseau": "Africa/Casablanca", "jours_actifs": ["jeudi"],
                   "heure_debut": "09:00", "heure_fin": "12:00", "intervalle_minutes": 20,
                   "contacts_par_creneau": 2}
        inserer = """INSERT INTO campagnes_kerix
            (identifiant, version_graphe, rubrique, brief, empreinte_brief, recherche_metier, creneau)
            VALUES (?, ?, ?, ?, ?, ?, ?)"""
        config = ("industrie", "graphe-v1", "rubrique-42", json.dumps(brief), empreinte(brief),
                  json.dumps(recherche), json.dumps(creneau))
        with closing(sqlite3.connect(self.chemin)) as base, base:
            journal_historique(base)
            initialiser(base)
            self.assertEqual(base.execute("SELECT count(*) FROM campagnes_kerix").fetchone(), (0,))
            base.execute(inserer, config)
            with self.assertRaises(sqlite3.IntegrityError):
                base.execute(inserer, ("industrie", "graphe-v2", *config[2:]))
        with closing(sqlite3.connect(self.chemin)) as base:
            initialiser(base)
            lignes = base.execute("""SELECT identifiant, version_graphe, rubrique, brief,
                empreinte_brief, recherche_metier, creneau FROM campagnes_kerix""").fetchall()
            self.assertEqual(lignes, [config])

    def test_echec_de_migration_atomique(self):
        with closing(sqlite3.connect(self.chemin)) as base:
            base.execute("CREATE TABLE campagnes_kerix(autre TEXT)")
            avant = list(base.iterdump())
            with self.assertRaises(sqlite3.OperationalError):
                initialiser(base)
        with closing(sqlite3.connect(self.chemin)) as base:
            self.assertEqual(base.execute("PRAGMA user_version").fetchone(), (0,))
            self.assertEqual(list(base.iterdump()), avant)

    def test_version_future_preservee(self):
        with closing(sqlite3.connect(self.chemin)) as base:
            base.execute("PRAGMA user_version = 9999")
            with self.assertRaises(ValueError):
                initialiser(base)
            self.assertEqual(base.execute("PRAGMA user_version").fetchone(), (9999,))
            self.assertEqual(list(base.execute("SELECT name FROM sqlite_schema")), [])

    def test_rejeu_pendant_une_ecriture(self):
        with closing(sqlite3.connect(self.chemin)) as base:
            initialiser(base)
            base.execute("INSERT INTO creneaux VALUES ('industrie', 'slot-1')")
            with closing(sqlite3.connect(self.chemin, timeout=0)) as reprise:
                initialiser(reprise)
