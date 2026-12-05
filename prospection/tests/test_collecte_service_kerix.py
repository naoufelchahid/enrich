"""T015 — collecte depuis la commande authentifiée, fournisseurs contrôlés."""

import json
import sqlite3
import unittest
from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, call, patch
from urllib.error import HTTPError
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

from prospection.collecte import Apify
from prospection.couverture.kerix import collecter
from prospection.couverture.journal import initialiser
from prospection.couverture.lots import cle_historique

from prospection import service
from prospection.tests.fixtures.kerix import domaines, horloge


class CollecteServiceKerix(unittest.TestCase):
    def setUp(self):
        self.journal = Path(self.enterContext(TemporaryDirectory())) / "journal.sqlite"
        jeu = domaines()
        self.parametres = dict(jeu["campagne"], recherche_metier=False)
        self.pages = jeu["pages"]
        self.lire_page = Mock(side_effect=lambda _, curseur: self.pages[curseur])
        self.serp = Mock(spec_set=["soumettre", "lire_resultats", "rapprocher"])
        self.serp.soumettre.return_value = {"id": "run-1", "defaultDatasetId": "dataset-1", "status": "SUCCEEDED"}
        homonymes = jeu["serp"]["K003"]
        officiel, = jeu["serp"]["K002"]
        self.serp.lire_resultats.return_value = [
            dict(officiel, entreprise="HORS", url="https://hors.example"),
            *homonymes, {"entreprise": "K004", "incident": "Indisponible"}, officiel,
        ]
        self.agent = Mock(spec_set=["modele", "decider"])
        self.agent.modele = "recette"
        self.agent.decider.side_effect = self.decider

    @staticmethod
    def decider(entree):
        ref, = entree["cibles"]
        preuve = next(iter(entree["preuves"]))
        return {"decisions": [{
            "entreprise": ref,
            "verdict": "confirme" if ref == "K002" else "ambigu",
            "domaine": "atelier-k002.example" if ref == "K002" else None,
            "references": [preuve],
            "justification": "Décision de recette",
        }]}

    def appeler(self, action="lancer", **modifications):
        identifiant = self.parametres["identifiant"]
        commande = {"action": action, "identifiant": identifiant}
        if action == "lancer":
            commande.update(self.parametres)
        commande.update(modifications)
        contexte = dict(mode="kerix", identifiant=identifiant, version_graphe="recette-v1",
                        workspace="atelier", workspace_authentifie="atelier", commande=commande)
        with closing(sqlite3.connect(self.journal)) as base:
            return service.executer(base, contexte, lire_page=self.lire_page, fournisseur_serp=self.serp,
                                    agent_serp=self.agent, horloge=horloge)

    def test_reprise_pagination_et_lecture_persistante_de_tous_les_dossiers(self):
        self.lire_page.side_effect = [self.pages[1], TimeoutError("page 2"), self.pages[2]]
        self.assertEqual(self.appeler("lire_couverture")["etat_collecte"], "non_lancee")
        partiel = self.appeler()
        self.assertEqual(partiel["etat_collecte"], "en_cours")
        self.assertEqual(partiel["progression"], {"pages_lues": 1, "entreprises_recensees": 2})
        self.assertEqual(self.appeler("lire_couverture"), partiel)
        self.serp.soumettre.assert_not_called()

        figee = self.appeler()
        self.assertEqual(figee["etat_collecte"], "figee")
        self.assertEqual(figee["effectif_depart"], 4)
        self.assertEqual(figee["parametres"], {
            **{cle: valeur for cle, valeur in self.parametres.items() if cle != "identifiant"},
            "intervalle_minutes": 10, "contacts_par_creneau": 4,
        })
        lignes = {ligne["reference_kerix"]: ligne for ligne in figee["dossiers"]}
        self.assertEqual(set(lignes), {"K001", "K002", "K003", "K004"})
        self.assertEqual(
            {ref: ligne["domaine"] for ref, ligne in lignes.items()},
            {"K001": "atelier-k001.example", "K002": "atelier-k002.example", "K003": None, "K004": None},
        )
        self.assertEqual(lignes["K003"]["categorie"], "sans_domaine")
        self.assertNotEqual(lignes["K003"]["motif"], lignes["K004"]["motif"])
        self.assertIsNone(lignes["K003"]["prochaine_action"])
        self.assertEqual(lignes["K004"]["prochaine_action"], "reprendre")
        self.assertEqual(set(self.serp.soumettre.call_args.args[1]), {"K002", "K003", "K004"})
        appels = self.serp.mock_calls[:]
        self.assertEqual(self.appeler("lire_couverture"), figee)
        self.assertEqual(self.serp.mock_calls, appels)
        self.assertEqual(self.appeler(), figee)
        self.serp.soumettre.assert_called_once()
        rubrique = self.parametres["rubrique"]
        self.assertEqual(self.lire_page.call_args_list, [call(rubrique, 1), call(rubrique, 2), call(rubrique, 2)])
        with self.assertRaises(ValueError):
            self.appeler(rubrique="autre rubrique")
        with closing(sqlite3.connect(self.journal)) as base:
            self.assertEqual(base.execute("SELECT version_graphe FROM campagnes_kerix").fetchone(), ("recette-v1",))

    def test_lit_la_progression_sur_une_autre_connexion_pendant_la_collecte(self):
        def lire(_, curseur):
            if curseur == 2:
                collecte = self.appeler("lire_couverture")
                self.assertEqual(collecte["etat_collecte"], "en_cours")
                self.assertEqual(collecte["progression"], {"pages_lues": 1, "entreprises_recensees": 2})
                self.serp.soumettre.assert_not_called()
            return self.pages[curseur]

        self.lire_page.side_effect = lire
        self.assertEqual(self.appeler()["effectif_depart"], 4)
        self.assertEqual(self.lire_page.call_count, 2)

    def test_lit_la_progression_dune_collecte_sans_configuration(self):
        self.lire_page.side_effect = [self.pages[1], TimeoutError("page 2")]
        with closing(sqlite3.connect(self.journal)) as base, self.assertRaises(TimeoutError):
            collecter(base, self.parametres, self.lire_page, horloge=horloge)

        collecte = self.appeler("lire_couverture")
        self.assertEqual(collecte["etat_collecte"], "en_cours")
        self.assertEqual(collecte["parametres"], {"rubrique": self.parametres["rubrique"]})
        self.assertEqual(collecte["progression"], {"pages_lues": 1, "entreprises_recensees": 2})
        self.assertEqual(self.lire_page.call_count, 2)
        self.assertEqual(self.serp.mock_calls, [])

    def test_lit_les_dossiers_dun_instantane_sans_configuration(self):
        with closing(sqlite3.connect(self.journal)) as base:
            collecter(base, self.parametres, self.lire_page, horloge=horloge)

        collecte = self.appeler("lire_couverture")
        self.assertEqual(collecte["etat_collecte"], "figee")
        self.assertEqual(collecte["parametres"], {"rubrique": self.parametres["rubrique"]})
        self.assertEqual(collecte["effectif_depart"], 4)
        self.assertEqual(
            {ligne["reference_kerix"]: ligne["domaine"] for ligne in collecte["dossiers"]},
            {"K001": "atelier-k001.example", "K002": None, "K003": None, "K004": None},
        )
        self.assertEqual(self.lire_page.call_count, 2)
        self.assertEqual(self.serp.mock_calls, [])

    def test_relance_avec_une_nouvelle_version_du_role_serp(self):
        fiche = next(f for f in self.pages[1]["fiches"] if f["id"] == "K002")
        self.lire_page.side_effect = None
        self.lire_page.return_value = {"fiches": [fiche], "suivante": None}

        confirme = self.appeler()["dossiers"][0]
        self.assertEqual((confirme["domaine"], confirme["prochaine_action"]),
                         ("atelier-k002.example", "rechercher_personne"))
        self.agent.decider.assert_called_once()

        def abstenir(entree):
            sortie = self.decider(entree)
            sortie["decisions"][0].update(verdict="preuves_insuffisantes", domaine=None)
            return sortie

        self.agent.modele = "recette-v2"
        self.agent.decider.side_effect = abstenir
        self.assertEqual(self.appeler("lire_couverture")["dossiers"], [confirme])
        self.agent.decider.assert_called_once()
        rejugee = self.appeler()
        ligne = rejugee["dossiers"][0]
        self.assertEqual((ligne["domaine"], ligne["motif"], ligne["prochaine_action"]),
                         (None, "preuves_insuffisantes", None))
        self.assertEqual(self.appeler("lire_couverture"), rejugee)
        self.assertEqual(self.appeler(), rejugee)
        self.assertEqual(self.agent.decider.call_count, 2)
        self.assertEqual(self.agent.decider.call_args_list[0], self.agent.decider.call_args_list[1])
        self.lire_page.assert_called_once()
        self.serp.soumettre.assert_called_once()
        self.serp.lire_resultats.assert_called_once()

    def test_soumission_incertaine_retrouve_le_run_sans_nouveau_demarrage(self):
        self.serp.soumettre.side_effect = TimeoutError("réponse perdue")
        incertaine = self.appeler()
        self.assertTrue(any(d["prochaine_action"] == "rapprocher" for d in incertaine["dossiers"]))
        acteur, requetes = self.serp.soumettre.call_args.args
        self.serp.rapprocher.return_value = [dict(self.serp.soumettre.return_value, acteur=acteur,
                                                input=requetes, startedAt=horloge().isoformat())]
        acquise = self.appeler()
        self.serp.soumettre.assert_called_once()
        self.serp.lire_resultats.assert_called_once()
        self.assertEqual(acquise["dossiers"][1]["domaine"], "atelier-k002.example")

    def test_rubrique_vide_figee_sans_serp(self):
        self.lire_page.side_effect = None
        self.lire_page.return_value = {"fiches": [], "suivante": None}
        collecte = self.appeler()
        self.assertEqual((collecte["etat_collecte"], collecte["effectif_depart"], collecte["dossiers"]),
                         ("figee", 0, []))
        self.assertEqual(self.appeler("lire_couverture"), collecte)
        self.serp.soumettre.assert_not_called()

    def test_incident_historique_relu_puis_remplace_apres_reprise(self):
        adresses = ["a@exemple.ma", "b@exemple.ma"]
        cle = cle_historique(self.parametres["identifiant"], adresses)
        with closing(sqlite3.connect(self.journal)) as base, base:
            initialiser(base)
            base.execute("INSERT INTO runs VALUES (?,?,?)", (cle, "historique", "dataset-historique"))
        self.serp = Apify("recette")
        entree = "actor-runs/historique/key-value-store/records/INPUT"

        def dossier(action):
            return next(ligne for ligne in self.appeler(action)["dossiers"] if ligne["reference_kerix"] == "K002")

        with patch.object(self.serp, "appeler", side_effect=TimeoutError("INPUT inaccessible")) as api:
            bloque = dossier("lancer")
            self.assertEqual((bloque["motif"], bloque["prochaine_action"]),
                             ("entree_run_historique_indisponible", "reprendre"))
            self.assertEqual(dossier("lire_couverture"), bloque)
            api.assert_called_once_with(entree)

        with patch.object(self.serp, "appeler", side_effect=[
            {"emails": adresses},
            {"data": {"id": "serp", "defaultDatasetId": "resultats-serp", "status": "SUCCEEDED"}},
            [],
        ]) as api:
            repris = dossier("lancer")
            self.assertEqual(repris["motif"], "ligne_serp_absente")
            self.assertEqual(dossier("lire_couverture"), repris)
            self.assertEqual(api.call_count, 3)

    def test_lit_et_relance_avec_le_brief_et_les_reglages_historiques(self):
        brief = {"offre": "Étude d’atelier", "langue": "français"}
        creneau = {"fuseau": "Africa/Casablanca", "jours_actifs": ["jeudi"],
                   "heure_debut": "09:00", "heure_fin": "12:00", "intervalle_minutes": 20,
                   "contacts_par_creneau": 2}
        for recherche in (False, True):
            with self.subTest(recherche=recherche):
                with closing(sqlite3.connect(self.journal)) as base, base:
                    initialiser(base)
                    base.execute("INSERT OR REPLACE INTO campagnes_kerix VALUES (?, ?, ?, ?, ?, ?, ?)",
                                 (self.parametres["identifiant"], "graphe-v1", self.parametres["rubrique"],
                                  json.dumps(brief), "empreinte", json.dumps({"recherche_browsentic": recherche}),
                                  json.dumps(creneau)))
                configuration = self.appeler("lire_couverture")["parametres"]
                self.assertEqual(configuration, {
                    "rubrique": self.parametres["rubrique"], "brief": brief, "recherche_metier": recherche, **creneau,
                })
                self.assertEqual(self.appeler(**configuration)["parametres"], configuration)
        self.assertEqual(self.lire_page.call_count, 2)
        self.serp.soumettre.assert_called_once()

    def test_commande_http_twenty_autorisee_par_le_workspace_de_la_session(self):
        from prospection.service_twenty import creer_application

        origine = "https://crm.example"
        identifiant = self.parametres["identifiant"]
        endpoint = f"{origine}/metadata"

        def metadata(requete, *, timeout):
            self.assertEqual(requete.full_url, endpoint)
            self.assertEqual(requete.get_method(), "POST")
            self.assertIn("currentWorkspace", json.loads(requete.data)["query"])
            autorisation = requete.get_header("Authorization")
            if autorisation == "Bearer expire":
                raise HTTPError(endpoint, 401, "Session expirée", {}, BytesIO())
            workspace = {"Bearer proprietaire": "atelier", "Bearer etranger": "autre"}[autorisation]
            return BytesIO(json.dumps({"data": {"currentUser": {
                "currentWorkspace": {"id": workspace}, "currentUserWorkspace": {"id": "membre"},
            }}}).encode())

        ouvrir = Mock(side_effect=metadata)
        application = validator(creer_application(
            self.journal, {identifiant: {"mode": "kerix", "workspace": "atelier"}},
            origine_twenty=origine, ouvrir_metadata=ouvrir, lire_page=self.lire_page,
            fournisseur_serp=self.serp, agent_serp=self.agent, horloge=horloge,
        ))

        def envoyer(commande, jeton=None, *, methode="POST", origine_requete=origine):
            corps = json.dumps(commande).encode()
            env = {"REQUEST_METHOD": methode, "PATH_INFO": "/kerix", "QUERY_STRING": "", "SCRIPT_NAME": "",
                   "HTTP_ORIGIN": origine_requete, "CONTENT_TYPE": "application/json",
                   "CONTENT_LENGTH": str(len(corps)), "wsgi.input": BytesIO(corps)}
            setup_testing_defaults(env)
            if jeton:
                env["HTTP_AUTHORIZATION"] = f"Bearer {jeton}"
            repondre = Mock()
            with closing(application(env, repondre)) as reponse:
                contenu = b"".join(reponse)
            statut, entetes = repondre.call_args.args[:2]
            self.assertEqual(dict(entetes)["Access-Control-Allow-Origin"], origine_requete)
            return int(statut.split()[0]), json.loads(contenu) if contenu else None

        self.assertEqual(envoyer({}, methode="OPTIONS", origine_requete="null"), (204, None))
        lancement = {**self.parametres, "action": "lancer"}
        lecture = {"identifiant": identifiant, "action": "lire_couverture"}
        for commande in (lancement, lecture):
            self.assertEqual(envoyer(commande)[0], 401)
            self.assertEqual(envoyer(commande, "expire")[0], 401)
            self.assertEqual(envoyer(commande, "etranger")[0], 403)
            self.assertEqual(envoyer(dict(commande, workspace="atelier"), "etranger")[0], 403)
        self.assertFalse(self.journal.exists())
        self.lire_page.assert_not_called()
        self.serp.soumettre.assert_not_called()

        statut, resultat = envoyer(lancement, "proprietaire", origine_requete="null")
        self.assertEqual(statut, 200)
        self.assertEqual(resultat["effectif_depart"], 4)
        self.assertEqual(envoyer(lecture, "proprietaire"), (200, resultat))
        self.assertEqual(envoyer(lancement, "proprietaire"), (200, resultat))
        self.assertEqual(envoyer(lecture, "etranger")[0], 403)
        self.assertEqual(self.lire_page.call_count, 2)
        self.serp.soumettre.assert_called_once()
