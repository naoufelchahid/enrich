"""T016 — entrées payantes et preuves des recherches de contacts Kerix."""

import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from prospection.collecte import Apify
from prospection.couverture import kerix, lots
from prospection.tests.fixtures.kerix import campagne, horloge


ACTEURS = {
    1: "pipelinelabs~lead-scraper-apollo-zoominfo-lusha-ppe",
    2: "harvestapi~linkedin-profile-scraper",
    3: "coregent~work-email-finder",
}


def domaine(ref):
    return f"atelier-{ref.lower()}.example"


def profil(ref):
    return f"https://www.linkedin.com/in/technicien-{ref.lower()}"


def personne(ref, nom, adresse, **champs):
    return {
        "entreprise": ref, "nom": nom, "fonction": "Responsable d’usinage",
        "employeur": f"Atelier {ref}", "email": f"{adresse}@{domaine(ref)}",
        "source": f"https://{domaine(ref)}/equipe",
        "extrait": f"{nom} dirige actuellement l’usinage chez Atelier {ref}.",
        **champs,
    }


def profil_harvest(ref, prenom, nom, poste, email):
    return {
        "firstName": prenom,
        "lastName": nom,
        "linkedinUrl": profil(ref),
        "currentPosition": [{
            "position": poste,
            "companyName": f"Atelier {ref}",
            "company": {"website": f"https://{domaine(ref)}"},
            "endDate": {"text": "Present"},
        }],
        "emails": [{"email": email}],
    }


class DecouverteKerix(unittest.TestCase):
    def setUp(self):
        self.campagne = campagne("decouverte")
        self.identifiant = self.campagne["identifiant"]
        self.journal = Path(self.enterContext(TemporaryDirectory())) / "journal.sqlite"
        self.references = ("K001", "K002", "K003", "K004", "K005", "K006", "K007")
        fiches = [
            {"id": ref, "fiche": f"https://kerix.example/fiches/{ref}",
             "nom": f"Atelier {ref}", "ville": "Meknès", "activite": "Usinage",
             "site": f"https://{domaine(ref)}" if ref != "K007" else None}
            for ref in self.references
        ]
        with closing(sqlite3.connect(self.journal)) as base:
            kerix.collecter(base, self.campagne,
                           lambda *_: {"fiches": fiches, "suivante": None}, horloge=horloge)
            with base:
                # K004 a un destinataire acquis. K005 a A rejeté et B en réserve.
                base.executemany("INSERT INTO decisions VALUES (?,?,?,?,?)", [
                    (self.identifiant, identite, json.dumps({
                        "verdict": "correspond", "entreprise": ref, "email": adresse,
                    }), json.dumps({"verdict": verdict}) if verdict else None, crm)
                    for identite, ref, adresse, verdict, crm in (
                        ("K004-A", "K004", "salma.tazi@atelier-k004.example", "accepte", "twenty-salma"),
                        ("K005-A", "K005", "nora.ali@atelier-k005.example", "rejete", None),
                        ("K005-B", "K005", "idriss.rami@atelier-k005.example", None, None),
                    )
                ])
        self.generique = {"entreprise": "K003", "email": "contact@atelier-k003.example",
                          "source": "https://atelier-k003.example/contact"}
        self.exterieure = personne("HORS", "Lina Idrissi", "lina.idrissi", linkedinUrl=profil("HORS"))
        self.hors_lot = personne("K004", "Leïla Bennis", "leila.bennis", linkedinUrl=profil("K004"))
        self.apify = Apify("jeton-de-recette")
        self.transport = self.enterContext(patch.object(self.apify, "appeler", side_effect=self.repondre))
        self.demarrages = Mock()
        self.lignes = []

    def repondre(self, chemin, donnees=None):
        url = urlsplit(chemin)
        if url.path.startswith("acts/") and url.path.endswith("/runs") and donnees is not None:
            acteur = url.path.split("/")[1]
            self.demarrages(acteur, donnees)
            return {"data": {"id": "run-recette", "defaultDatasetId": "preuves-recette", "status": "SUCCEEDED"}}
        if url.path == "datasets/preuves-recette/items":
            return self.lignes if parse_qs(url.query)["offset"] == ["0"] else []
        self.fail(f"Appel Apify inattendu pour cette recette : {chemin}")

    def rechercher(self, passage, profils=None):
        # Frontière publique de T020. Import local pour exécuter chaque cas
        # indépendamment tant que l’adaptateur de production est absent.
        from prospection.couverture.decouverte import rechercher

        with closing(sqlite3.connect(self.journal)) as base:
            return rechercher(base, self.campagne, self.apify, passage=passage,
                              acteurs=ACTEURS, profils=profils or {}, horloge=horloge)

    def verifier_lot(self, passage, membres):
        self.demarrages.assert_called_once()
        acteur, entree = self.demarrages.call_args.args
        self.assertEqual(acteur, ACTEURS[passage])
        domaines = [domaine(ref) for ref in membres]
        if passage == 1:
            self.assertCountEqual(entree["companyDomainIncludes"], domaines)
            self.assertCountEqual(entree["companyNameIncludes"], [f"Atelier {ref}" for ref in membres])
        elif passage == 2:
            self.assertCountEqual(entree["urls"], [profil(ref) for ref in membres])
        else:
            sites = [urlsplit(site if "://" in site else f"//{site}").hostname
                     for site in entree["companies"]]
            self.assertCountEqual(sites, domaines)
        with closing(sqlite3.connect(self.journal)) as base:
            entrees = base.execute("""
                SELECT e.entreprise, l.acteur, r.run, r.dataset, k.nom, e.valeur
                FROM entrees_lots_kerix e JOIN lots_kerix l ON l.id=e.lot
                LEFT JOIN runs r ON r.cle=l.id
                LEFT JOIN entreprises_kerix k ON k.campagne=e.campagne AND k.reference=e.entreprise
                WHERE e.campagne=? AND e.famille='recherche' AND e.passage=?
                """, (self.identifiant, passage)).fetchall()
            self.assertCountEqual(
                [entree[:4] for entree in entrees],
                [(ref, ACTEURS[passage], "run-recette", "preuves-recette") for ref in membres],
            )
            cle_rapprochement = profil if passage == 2 else domaine
            self.assertCountEqual(
                [(ref, valeur) for ref, _, _, _, _, valeur in entrees],
                [(ref, cle_rapprochement(ref)) for ref in membres],
            )
            if passage == 1:
                self.assertCountEqual(
                    [(nom, valeur) for _, _, _, _, nom, valeur in entrees],
                    [(f"Atelier {ref}", domaine(ref)) for ref in membres],
                )
            self.assertEqual(kerix.lire_instantane(base, self.identifiant)["effectif"], 7)

    def verifier_candidat(self, resultats, attendu):
        ref = attendu["entreprise"]
        self.assertIn(ref, resultats)
        candidats = resultats[ref]["candidats"]
        self.assertEqual(len(candidats), 1, resultats[ref])
        candidat = candidats[0]
        for champ in ("entreprise", "nom", "fonction", "employeur", "email"):
            self.assertEqual(candidat[champ], attendu[champ])
        self.assertTrue(candidat["identite"])
        self.assertEqual(candidat.get("linkedinUrl"), attendu.get("linkedinUrl"))
        return candidat

    def verifier_preuve(self, resultats, attendu):
        candidat = self.verifier_candidat(resultats, attendu)
        self.assertTrue(any(
            preuve["url"] == attendu["source"] and preuve["extrait"] == attendu["extrait"]
            and preuve["empreinte"] for preuve in candidat["preuves"]
        ), candidat["preuves"])

    def verifier_relecture(self, passage, resultats, profils=None):
        self.transport.reset_mock()
        relus = self.rechercher(passage, profils)
        self.transport.assert_not_called()
        self.assertEqual(relus, resultats)
        return relus

    def test_recherche_1_groupe_les_domaines_et_isole_la_boite_generique(self):
        contact = personne("K001", "Salma Tazi", "salma.tazi", linkedinUrl=profil("K001"))
        self.lignes = [self.exterieure, self.generique, self.hors_lot, contact]
        resultats = self.rechercher(1)

        self.verifier_lot(1, ("K001", "K002", "K003", "K006"))
        self.assertLessEqual(resultats.keys(), {"K001", "K002", "K003", "K006"})
        self.verifier_preuve(resultats, contact)
        self.assertFalse(resultats.get("K002", {}).get("candidats"))
        self.assertFalse(resultats.get("K006", {}).get("candidats"))
        self.assertEqual(resultats["K003"]["candidats"], [])
        coordonnee, = resultats["K003"]["generiques"]
        self.assertEqual((coordonnee["email"], coordonnee["source"]),
                         ("contact@atelier-k003.example", "https://atelier-k003.example/contact"))
        self.verifier_relecture(1, resultats)

    def test_recherche_2_groupe_les_profils_exploitables_et_rapproche_par_url(self):
        profils = {ref: [profil(ref)] for ref in ("K001", "K002", "K004", "K005", "K006", "K007")}
        profils["K003"] = ["https://www.linkedin.com/company/atelier-k003"]
        # K002 n’a aucune ligne. Les profils valides arrivent dans l’ordre inverse,
        # sans clé Kerix dans le dataset.
        self.lignes = [
            profil_harvest("K006", "Idriss", "Rami", "Chef d’atelier",
                           "idriss.rami@atelier-k006.example"),
            profil_harvest("HORS", "Lina", "Idrissi", "Directrice d’usine",
                           "lina.idrissi@atelier-hors.example"),
            profil_harvest("K001", "Salma", "Tazi", "Directrice de production",
                           "salma.tazi@atelier-k001.example"),
        ]
        resultats = self.rechercher(2, profils)

        self.verifier_lot(2, ("K001", "K002", "K006"))
        relus = self.verifier_relecture(2, resultats, profils)
        self.assertLessEqual(relus.keys(), {"K001", "K002", "K006"})
        self.assertFalse(relus.get("K002", {}).get("candidats"))
        for attendu in (
            personne("K001", "Salma Tazi", "salma.tazi",
                     fonction="Directrice de production", linkedinUrl=profil("K001")),
            personne("K006", "Idriss Rami", "idriss.rami",
                     fonction="Chef d’atelier", linkedinUrl=profil("K006")),
        ):
            with self.subTest(entreprise=attendu["entreprise"]):
                candidat = self.verifier_candidat(relus, attendu)
                extraits = "\n".join(
                    preuve["extrait"] for preuve in candidat["preuves"]
                    if preuve["url"] == attendu["linkedinUrl"] and preuve["empreinte"]
                )
                self.assertIn(attendu["fonction"], extraits)
                self.assertIn(attendu["employeur"], extraits)

    def test_recherche_3_repart_du_domaine_sans_profil_ni_correspondance(self):
        # Résultats déjà acquis lorsque le dernier passage est ouvert.
        with closing(sqlite3.connect(self.journal)) as base:
            lots.executer(base, self.identifiant, "recherche", 1, ACTEURS[1],
                          lambda _: {"K003": domaine("K003")}, 50,
                          lambda *_: {"K003": {"candidats": [], "generiques": [self.generique]}})
            lots.executer(base, self.identifiant, "recherche", 2, ACTEURS[2],
                          lambda _: {"K002": profil("K002")}, 50,
                          lambda *_: {"K002": {"candidats": [], "generiques": []}})
        b = personne("K003", "Meryem Amrani", "meryem.amrani")
        a = personne("K002", "Omar Rami", "omar.rami", domaine=domaine("K002"))
        sans_cle = {k: v for k, v in a.items() if k != "entreprise"}
        self.lignes = [self.hors_lot, b, self.exterieure, sans_cle]
        resultats = self.rechercher(3)

        self.verifier_lot(3, ("K001", "K002", "K003", "K006"))
        self.assertLessEqual(resultats.keys(), {"K001", "K002", "K003", "K006"})
        self.assertFalse(resultats.get("K001", {}).get("candidats"))
        self.assertFalse(resultats.get("K006", {}).get("candidats"))
        self.verifier_preuve(resultats, a)
        self.verifier_preuve(resultats, b)
        self.verifier_relecture(3, resultats)

    def test_recherche_2_ne_paie_pas_un_lot_sans_profil_eligible(self):
        self.rechercher(2, {"K004": [profil("K004")], "K007": [profil("K007")]})
        self.transport.assert_not_called()
