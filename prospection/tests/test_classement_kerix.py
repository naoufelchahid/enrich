"""T017 — contrat du classement natif à la frontière du premier lot payant."""

import sqlite3
import unittest
from contextlib import closing
from copy import deepcopy
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from prospection.collecte import Apify
from prospection.graphe import empreinte
from prospection.service import traiter_commande_kerix
from prospection.tests.fixtures.kerix import PRIMAIRE, campagne, horloge
from prospection.verification import verifier_entreprises


PRODUCTION = {"raison": "Proposer un suivi de production à la direction d’usine."}
GOUVERNANCE = {"raison": "Proposer une revue de gouvernance à la direction générale."}
CAMPAGNE = "classement-kerix"


def candidature(ref, lettre, nom, fonction, extrait):
    identifiant = f"{ref}-{lettre}"
    domaine = f"atelier-{ref.lower()}.example"
    email = f"{nom.lower().replace(' ', '.')}@{domaine}"
    source = f"https://{domaine}/equipe/{lettre.lower()}"
    extrait = f"{extrait} Adresse professionnelle de {nom} : {email}."
    return {
        "id": identifiant, "entreprise": ref, "nom": nom, "fonction": fonction,
        "employeur": f"Atelier {ref}", "email": email,
        "preuves": [{"url": source, "extrait": extrait, "empreinte": empreinte(extrait)}],
    }


def rang(candidat, role, motif):
    return {
        "entreprise": candidat["entreprise"], "candidat": candidat["id"],
        "role": role, "motif": motif, "source": candidat["preuves"][0]["url"],
    }


class ClassementKerix(unittest.TestCase):
    def setUp(self):
        self.usine = candidature("K001", "A", "Salma Tazi", "Directrice d’usine",
                                 "Salma Tazi décide des outils de production chez Atelier K001.")
        self.dg = candidature("K001", "B", "Omar Rami", "Directeur général",
                              "Omar Rami pilote la gouvernance chez Atelier K001.")
        self.repli = candidature("K001", "C", "Lina Idrissi", "Coordinatrice de production",
                                 "Lina Idrissi coordonne la production chez Atelier K001.")
        self.autre = candidature("K002", "A", "Nora Ali", "Directrice d’usine",
                                 "Nora Ali dirige la production chez Atelier K002.")
        # La découverte rend volontairement les candidats dans un autre ordre.
        self.dossiers = {"K001": [self.dg, self.repli, self.usine]}
        self.production = [
            rang(self.usine, "decideur", "Décide des outils visés par le brief de production."),
            rang(self.repli, "repli", "Coordonne la production. Pouvoir de décision non établi."),
            rang(self.dg, "repli", "Le brief vise le fonctionnement de l’usine."),
        ]

    def executer_classement(self, brief, lignes, adresses):
        fiches = [
            {"id": ref, "fiche": f"https://kerix.example/fiches/{ref}",
             "nom": f"Atelier {ref}", "ville": "Meknès", "activite": "Usinage",
             "site": f"https://atelier-{ref.lower()}.example"}
            for ref in ("K001", "K002")
        ]
        agent = Mock(return_value={"classement": deepcopy(lignes)})
        apify = Apify("jeton-de-recette")
        appels_payants = []

        def repondre(chemin, donnees=None):
            if donnees is not None:
                appels_payants.append((chemin, donnees.get("emails")))
                return {"data": {"id": "run-recette", "defaultDatasetId": "dataset-recette",
                                 "status": "SUCCEEDED"}}
            if chemin.startswith("datasets/dataset-recette/items?"):
                return []
            self.fail(f"Appel Apify inattendu dans la recette de classement ({chemin})")

        with TemporaryDirectory() as dossier, patch.object(apify, "appeler", side_effect=repondre):
            chemin = Path(dossier) / "journal.sqlite"
            with closing(sqlite3.connect(chemin)) as base:
                traiter_commande_kerix(
                    base, CAMPAGNE, dict(campagne(CAMPAGNE), action="lancer", brief=brief),
                    lire_page=lambda *_: {"fiches": fiches, "suivante": None}, horloge=horloge,
                )
            with closing(sqlite3.connect(chemin)) as base:
                # Frontière de recette de T021, après le gel réel de la cible.
                from prospection.couverture.classement import classer_avant_verification

                resultat = classer_avant_verification(
                    base, CAMPAGNE, deepcopy(self.dossiers), agent=agent,
                    verifier=partial(verifier_entreprises, apify, base, CAMPAGNE),
                )
            with closing(sqlite3.connect(chemin)) as base:
                reservations = base.execute(
                    "SELECT entreprise, valeur FROM entrees_lots_kerix "
                    "WHERE campagne=? AND famille='verification'", (CAMPAGNE,),
                ).fetchall()

        agent.assert_called_once()
        entree, = agent.call_args.args
        self.assertEqual(entree["brief"], brief)
        self.assertEqual(entree.get("brief_version"), empreinte(brief))
        recus = {dossier["id"]: dossier["candidats"] for dossier in entree["entreprises"]}
        self.assertEqual(recus.keys(), self.dossiers.keys())
        for ref, candidats in self.dossiers.items():
            self.assertCountEqual(recus[ref], candidats)

        self.assertEqual(appels_payants, [
            (f"acts/{PRIMAIRE}/runs", sorted(adresses.values())),
        ] if adresses else [])
        self.assertCountEqual(reservations, list(adresses.items()))
        return resultat

    def verifier_incident(self, lignes, autres_rangs=(), adresses=None):
        resultat = self.executer_classement(PRODUCTION, lignes, adresses or {})
        self.assertEqual(resultat["classement"], list(autres_rangs))
        self.assertEqual(resultat["incidents"].keys(), {"K001"})
        self.assertTrue(resultat["incidents"]["K001"]["motif"].strip())

    def test_le_brief_versionne_inverse_le_premier_rang_et_l_adresse_soumise(self):
        gouvernance = [
            rang(self.dg, "decideur", "Pilote la gouvernance visée par le brief."),
            rang(self.usine, "repli", "Sa délégation porte sur les outils de production."),
            rang(self.repli, "repli", "Aucune délégation de gouvernance établie."),
        ]
        for brief, lignes, premier in (
            (PRODUCTION, self.production, self.usine),
            (GOUVERNANCE, gouvernance, self.dg),
        ):
            with self.subTest(brief=brief["raison"]):
                resultat = self.executer_classement(brief, lignes, {"K001": premier["email"]})
                self.assertEqual(resultat["classement"], lignes)
                self.assertFalse(resultat["incidents"])

    def test_un_pouvoir_incertain_reste_un_repli_verifiable_sur_source_officielle(self):
        self.dossiers["K001"] = [self.repli]
        repli = self.production[1]
        resultat = self.executer_classement(PRODUCTION, [repli], {"K001": self.repli["email"]})
        self.assertEqual(resultat["classement"], [repli])
        self.assertFalse(resultat["incidents"])

    def test_un_candidat_d_une_autre_entreprise_bloque_seulement_le_dossier_concerne(self):
        self.dossiers["K002"] = [self.autre]
        autre_rang = rang(self.autre, "decideur", "Dirige la production d’Atelier K002.")
        croise = dict(autre_rang, entreprise="K001")
        self.verifier_incident(
            [*self.production[:-1], croise, autre_rang],
            [autre_rang], {"K002": self.autre["email"]},
        )

    def test_identifiants_invalides_bloquent_avant_verification(self):
        dernier = self.production[-1]
        sans_identifiant = {cle: valeur for cle, valeur in dernier.items() if cle != "candidat"}
        for cas, fin in (
            ("inventé", [dict(dernier, candidat="K001-inventé")]),
            ("champ absent", [sans_identifiant]),
            ("candidat omis", []),
            ("répété dans une liste exhaustive", [dernier, self.production[0]]),
        ):
            with self.subTest(cas=cas):
                self.verifier_incident([*self.production[:-1], *fin])

    def test_source_absente_inventee_ou_empruntee_bloque_avant_verification(self):
        dernier = self.production[-1]
        sans_source = {cle: valeur for cle, valeur in dernier.items() if cle != "source"}
        for cas, ligne in (
            ("absente", sans_source),
            ("inventée", dict(dernier, source="https://atelier-k001.example/invention")),
            ("connue mais rattachée à une autre personne",
             dict(dernier, source=self.usine["preuves"][0]["url"])),
        ):
            with self.subTest(cas=cas):
                self.verifier_incident([*self.production[:-1], ligne])


if __name__ == "__main__":
    unittest.main()
