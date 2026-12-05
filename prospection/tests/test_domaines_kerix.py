"""T011 — passage SERP, application par clé Kerix et reprise (FR-002, FR-013).

Point d'entrée proposé à T014 : resoudre(base, campagne, fiches, fournisseur,
acteur=..., horloge=...) prend les fiches déjà figées et rend les dossiers par
référence Kerix. Les actions proposées sont « reprendre » pour un incident
de recherche et « rapprocher » pour un démarrage incertain.
Le double fournisseur parle le format interne du contrat de
lots : soumettre(acteur, requetes) rend les références Apify, lire_resultats(run)
rend des lignes normalisées, et rapprocher(acteur, requetes, ...) rend les
exécutions candidates. Les requêtes sont indexées par référence Kerix.
"""

import json
import sqlite3
import unittest
from contextlib import closing
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from prospection.collecte import Apify
from prospection.couverture.journal import initialiser
from prospection.tests.fixtures.kerix import domaines, horloge


ACTEUR = "apify~google-search-scraper"


class DomainesKerix(unittest.TestCase):
    def setUp(self):
        dossier = self.enterContext(TemporaryDirectory())
        self.chemin = Path(dossier) / "journal.sqlite3"
        with self.ouvrir() as base:
            initialiser(base)

        jeu = domaines()
        self.campagne = dict(jeu["campagne"], mode="kerix", version_graphe="recette-v1")
        fiches = {fiche["id"]: fiche for page in jeu["pages"].values() for fiche in page["fiches"]}
        self.fiches = list(fiches.values())
        # Même nom que K002, mais autre ville. Le nom seul ne relie pas les résultats.
        fiches["K003"].update(nom="Atelier K002", ville="Fès")
        self.officiel, = jeu["serp"]["K002"]
        est, ouest = jeu["serp"]["K003"]
        homonymes = [
            dict(est, titre="Atelier K002", extrait="Atelier K002 — Usinage à Rabat."),
            dict(ouest, titre="Atelier K002", extrait="Atelier K002 — Menuiserie à Fès."),
        ]
        hors_rubrique = dict(self.officiel, entreprise="HORS", url="https://hors.example")
        incident = {"entreprise": "K004", "incident": str(jeu["serp"]["K004"])}
        self.run = {"id": "run-serp-1", "defaultDatasetId": "dataset-serp-1", "status": "SUCCEEDED"}
        self.fournisseur = Mock(spec_set=["soumettre", "lire_resultats", "rapprocher"])
        self.fournisseur.soumettre.return_value = self.run
        # La première ligne est étrangère et le résultat positif arrive en dernier.
        self.fournisseur.lire_resultats.return_value = [hors_rubrique, *homonymes, incident, self.officiel]
        self.fournisseur.rapprocher.return_value = []
        self.agent = Mock(spec_set=["modele", "decider"])
        self.agent.modele = "serp-controle"
        self.agent.decider.side_effect = self.decision_de_recette

    @staticmethod
    def decision(entree, confirmations=None, ambigus=()):
        confirmations = confirmations or {}
        preuve = next(iter(entree["preuves"]))
        decisions = []
        for ref in entree["cibles"]:
            domaine, source = confirmations.get(ref, (None, preuve))
            verdict = "confirme" if domaine else "ambigu" if ref in ambigus else "preuves_insuffisantes"
            decisions.append(dict(entreprise=ref, verdict=verdict, domaine=domaine,
                                  references=[source], justification="Décision contrôlée de recette."))
        return {"decisions": decisions}

    def decision_de_recette(self, entree):
        sources = {
            "K002": "https://atelier-k002.example",
            "K004": "https://usinages-du-maroc.example",
        }
        confirmations = {}
        for ref, url in sources.items():
            for source, preuve in entree["preuves"].items():
                if ref in entree["cibles"] and preuve["url"].rstrip("/") == url:
                    confirmations[ref] = (urlsplit(url).hostname, source)
        return self.decision(entree, confirmations)

    def ouvrir(self):
        return closing(sqlite3.connect(self.chemin))

    def resoudre(self, base, fournisseur=None, *, heure=horloge):
        from prospection.couverture.domaines import resoudre

        return resoudre(base, self.campagne, self.fiches,
                        self.fournisseur if fournisseur is None else fournisseur,
                        acteur=ACTEUR, horloge=heure, agent=self.agent)

    def test_lot_serp_groupe_seulement_les_sites_manquants(self):
        with self.ouvrir() as base:
            dossiers = self.resoudre(base)

        self.fournisseur.soumettre.assert_called_once()
        acteur, requetes = self.fournisseur.soumettre.call_args.args
        self.assertEqual(acteur, ACTEUR)
        self.assertCountEqual(requetes, ["K002", "K003", "K004"])
        self.assertEqual(
            {ref: (entree["nom"], entree["ville"], entree["activite"]) for ref, entree in requetes.items()},
            {
                "K002": ("Atelier K002", "Meknès", "Usinage"),
                "K003": ("Atelier K002", "Fès", "Usinage"),
                "K004": ("Atelier K004", "Meknès", "Usinage"),
            },
        )
        self.assertEqual(dossiers["K001"]["domaine"], "atelier-k001.example")

    def test_site_kerix_intermediaire_declenche_la_resolution_serp(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter

        for site in ("https://www.linkedin.com/company/atlas", "https://wa.me/212600000000",
                     "https://maps.app.goo.gl/AbCdEf", "https://whatsapp.com/",
                     "https://api.whatsapp.com/send?phone=212600000000"):
            with self.subTest(site=site):
                self.chemin = self.chemin.with_name(f"{urlsplit(site).hostname}.sqlite3")
                fiche = dict(self.fiches[0], nom="Atlas", site=site)
                candidat = {"entreprise": "K001", "url": site, "titre": "Site officiel de Atlas",
                            "extrait": "Usinage à Meknès."}
                self.fournisseur.reset_mock()
                self.fournisseur.lire_resultats.return_value = [candidat]
                with self.ouvrir() as base:
                    collecter(base, self.campagne, lambda *_: {"fiches": [fiche], "suivante": None})
                    dossier = resoudre(base, self.campagne, [], self.fournisseur, horloge=horloge, agent=self.agent)["K001"]

                self.fournisseur.soumettre.assert_called_once_with(
                    ACTEUR, {"K001": {"nom": "Atlas", "ville": "Meknès", "activite": "Usinage"}})
                self.assertEqual(dossier["etat_resolution"], "sans_domaine")
                self.assertEqual(dossier["preuve"]["lignes"], [candidat])
                self.assertIsNone(dossier["domaine"])
                self.assertIsNone(dossier["prochaine_action"])
                self.assertIsNone(dossier["personne"])

    def test_applique_par_cle_et_distingue_homonymes_et_incident(self):
        with self.ouvrir() as base:
            dossiers = self.resoudre(base)

        self.assertCountEqual(dossiers, ["K001", "K002", "K003", "K004"])
        self.assertEqual(
            {ref: dossier["domaine"] for ref, dossier in dossiers.items()},
            {"K001": "atelier-k001.example", "K002": "atelier-k002.example", "K003": None, "K004": None},
        )
        self.assertEqual(dossiers["K002"]["source"], self.officiel["url"])
        homonymes, incident = dossiers["K003"], dossiers["K004"]
        self.assertEqual(homonymes["etat_resolution"], "sans_domaine")
        self.assertTrue(homonymes["motif"])
        self.assertEqual(incident["etat_resolution"], "incident")
        self.assertTrue(incident["motif"])
        self.assertNotEqual(incident["motif"], homonymes["motif"])
        self.assertEqual(incident["prochaine_action"], "reprendre")
        self.assertNotEqual(incident["prochaine_action"], homonymes["prochaine_action"])

    def test_reprise_apres_soumission_incertaine_ne_redemarre_pas_le_lot(self):
        recus = []
        copie = self.chemin.with_name("journal-coupure.sqlite3")

        def soumettre(acteur, requetes):
            recus.append(dict(self.run, acteur=acteur, input=requetes, startedAt=horloge().isoformat()))
            # Capturer l’état validé à la réception, avant le traitement du délai dépassé.
            with self.ouvrir() as source, closing(sqlite3.connect(copie)) as destination:
                source.backup(destination)
            raise TimeoutError("Réponse de démarrage perdue après réception par Apify")

        self.fournisseur.soumettre.side_effect = soumettre
        with self.ouvrir() as base:
            try:
                self.resoudre(base)
            except TimeoutError:
                pass
        self.fournisseur.soumettre.assert_called_once()
        self.fournisseur.lire_resultats.assert_not_called()
        recu, = recus

        # Le client de reprise voit deux exécutions compatibles et ne peut en choisir une.
        reprise = Mock(spec_set=["soumettre", "lire_resultats", "rapprocher"])
        reprise.rapprocher.return_value = [
            recu, dict(recu, id="run-serp-2", defaultDatasetId="dataset-serp-2"),
        ]
        with closing(sqlite3.connect(copie)) as base:
            dossiers = self.resoudre(base, reprise, heure=lambda: horloge().replace(minute=5))

        reprise.rapprocher.assert_called()
        self.assertEqual(reprise.rapprocher.call_args.args[:2], (ACTEUR, recu["input"]))
        reprise.soumettre.assert_not_called()
        reprise.lire_resultats.assert_not_called()
        self.assertCountEqual(dossiers, ["K001", "K002", "K003", "K004"])
        for ref in ("K002", "K003", "K004"):
            with self.subTest(ref=ref):
                self.assertIsNone(dossiers[ref]["domaine"])
                self.assertEqual(dossiers[ref]["etat_resolution"], "incident")
                self.assertEqual(dossiers[ref]["prochaine_action"], "rapprocher")

    def test_client_apify_relit_le_dataset_connu_apres_coupure(self):
        client = Apify("jeton-de-test")
        appels = []
        requetes = {}
        lecture_interrompue = True

        def appeler(chemin, entree=None):
            nonlocal lecture_interrompue
            appels.append(chemin)
            if entree is not None:
                self.assertEqual(chemin, f"acts/{ACTEUR}/runs")
                for url in entree["queries"].splitlines():
                    terme, = parse_qs(urlsplit(url).query)["q"]
                    requetes[terme] = url
                self.assertCountEqual(requetes, ["Atelier K002 Meknès Usinage",
                                                  "Atelier K002 Fès Usinage", "Atelier K004 Meknès Usinage"])
                return {"data": self.run}
            if chemin == "actor-runs/run-serp-1":
                return {"data": self.run}
            url = urlsplit(chemin)
            self.assertEqual(url.path, "datasets/dataset-serp-1/items")
            if lecture_interrompue:
                lecture_interrompue = False
                with self.ouvrir() as lecture:
                    self.assertEqual(lecture.execute("SELECT run, dataset FROM runs").fetchall(),
                                     [("run-serp-1", "dataset-serp-1")])
                raise TimeoutError("Dataset temporairement inaccessible")
            offset, = parse_qs(url.query)["offset"]
            pages = [
                {"searchQuery": {"term": "Atelier K004 Meknès Usinage"}, "organicResults": []},
                {"searchQuery": {"term": "Atelier K002 Meknès Usinage"},
                 "organicResults": [{"title": self.officiel["titre"], "url": self.officiel["url"],
                                     "description": self.officiel["extrait"]}]},
            ]
            return pages[int(offset):int(offset) + 1]

        with patch.object(client, "appeler", side_effect=appeler):
            with self.ouvrir() as base:
                self.assertEqual(self.resoudre(base, client)["K002"]["prochaine_action"], "reprendre")
            with self.ouvrir() as base:
                dossiers = self.resoudre(base, client)

        self.assertEqual(appels.count(f"acts/{ACTEUR}/runs"), 1)
        self.assertEqual(dossiers["K002"]["domaine"], "atelier-k002.example")
        self.assertEqual(dossiers["K002"]["preuve"]["concordance"],
                         {"nom": "Atelier K002", "ville": "Meknès", "activite": "Usinage"})
        self.assertIsNone(dossiers["K002"]["personne"])
        self.assertEqual(dossiers["K003"]["etat_resolution"], "incident")
        self.assertEqual(dossiers["K004"]["etat_resolution"], "sans_domaine")

    def test_client_apify_actualise_la_preuve_des_incidents_a_la_relecture(self):
        from prospection.couverture.kerix import collecter

        self.fiches[2]["ville"] = self.fiches[1]["ville"]
        client = Apify("jeton-de-test")
        page_inexploitable = {"searchQuery": {"term": "Atelier K002 Meknès Usinage"},
                             "organicResults": [None]}
        pages = [{"searchQuery": {"term": "Atelier K004 Meknès Usinage"}, "organicResults": []}]

        def appeler(chemin, entree=None):
            if entree is not None:
                self.assertEqual(chemin, f"acts/{ACTEUR}/runs")
                return {"data": self.run}
            if chemin == f"actor-runs/{self.run['id']}":
                return {"data": self.run}
            url = urlsplit(chemin)
            self.assertEqual(url.path, f"datasets/{self.run['defaultDatasetId']}/items")
            return list(pages) if parse_qs(url.query)["offset"] == ["0"] else []

        with patch.object(client, "appeler", side_effect=appeler) as appels:
            with self.ouvrir() as base:
                collecter(base, self.campagne, lambda *_: {"fiches": self.fiches, "suivante": None})
                avant = self.resoudre(base, client)
            self.assertEqual(avant["K004"]["etat_resolution"], "sans_domaine")
            for ref in ("K002", "K003"):
                self.assertEqual(avant[ref]["motif"], "ligne_serp_absente")
                self.assertEqual(avant[ref]["preuve"]["lignes"], [])

            pages[:] = [
                page_inexploitable,
                {"searchQuery": {"term": "Atelier K004 Meknès Usinage"}, "organicResults": [None]},
            ]
            with self.ouvrir() as base:
                apres = self.resoudre(base, client)
            pages.clear()
            with self.ouvrir() as base:
                relus = self.resoudre(base, client)

        self.assertEqual(sum(appel.args[0] == f"acts/{ACTEUR}/runs" for appel in appels.call_args_list), 1)
        self.assertEqual(apres["K004"], avant["K004"])
        for ref in ("K002", "K003"):
            with self.subTest(ref=ref):
                dossier = apres[ref]
                self.assertEqual(dossier["etat_resolution"], "incident")
                self.assertEqual(dossier["motif"], "ligne_serp_inexploitable")
                self.assertEqual(dossier["prochaine_action"], "reprendre")
                ligne, = dossier["preuve"]["lignes"]
                self.assertEqual(ligne["brut"], page_inexploitable)
                self.assertEqual(relus[ref], dossier)

    def test_client_apify_rapproche_sur_entree_exacte_et_fenetre(self):
        client = Apify("jeton-de-test")
        entree_envoyee = None
        appels_entree = []

        def appeler(chemin, entree=None):
            nonlocal entree_envoyee
            if entree is not None:
                self.assertIsNone(entree_envoyee, "Une reprise a envoyé un second POST")
                entree_envoyee = entree
                with self.ouvrir() as lecture:
                    conservee, acteur, debut, fin = lecture.execute("""SELECT s.entree, l.acteur, s.debut, s.fin
                        FROM soumissions_serp s JOIN lots_kerix l ON l.id=s.lot""").fetchone()
                self.assertEqual(json.loads(conservee), entree)
                self.assertEqual(acteur, ACTEUR)
                self.assertEqual(debut, horloge().isoformat())
                self.assertGreater(fin, debut)
                raise TimeoutError()
            url = urlsplit(chemin)
            if url.path == f"acts/{ACTEUR}/runs":
                params = parse_qs(url.query)
                self.assertIn("startedAfter", params)
                self.assertIn("startedBefore", params)
                candidats = [
                    dict(self.run, id="tardif", startedAt=horloge().replace(minute=4).isoformat()),
                    dict(self.run, id="autre", startedAt=horloge().isoformat()),
                    dict(self.run, startedAt=horloge().isoformat()),
                ]
                return {"data": {"items": candidats if params["offset"] == ["0"] else []}}
            if chemin.endswith("/records/INPUT"):
                identifiant = chemin.split("/")[1]
                appels_entree.append(identifiant)
                if identifiant == "autre":
                    return dict(entree_envoyee, queries=entree_envoyee["queries"].replace("#", "#autre-"))
                self.assertEqual(identifiant, self.run["id"])
                return entree_envoyee
            if chemin == "actor-runs/run-serp-1":
                return {"data": self.run}
            self.assertEqual(url.path, "datasets/dataset-serp-1/items")
            return []

        with patch.object(client, "appeler", side_effect=appeler):
            with self.ouvrir() as base:
                self.assertEqual(self.resoudre(base, client)["K002"]["prochaine_action"], "rapprocher")
            with self.ouvrir() as base:
                dossiers = self.resoudre(base, client, heure=lambda: horloge().replace(minute=5))
                self.assertEqual(base.execute("SELECT run, dataset FROM runs").fetchall(),
                                 [("run-serp-1", "dataset-serp-1")])
        self.assertCountEqual(appels_entree, ["autre", "run-serp-1"])
        self.assertEqual(dossiers["K002"]["motif"], "ligne_serp_absente")

    def test_client_apify_clot_les_homonymes_indissociables(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter

        client = Apify("jeton-de-test")
        officiel = [{"title": self.officiel["titre"], "url": self.officiel["url"],
                     "description": self.officiel["extrait"]}]
        for nom, limite, organiques, lecture_incomplete, variante in (
            ("vide", 2, [], False, False),
            ("requete_commune", 2, officiel, False, False),
            ("resultat_nul", 2, [None], False, False),
            ("resultat_sans_titre", 2, [officiel[0], dict(officiel[0], title=None)], False, False),
            ("groupe", 2, officiel, False, True),
            ("fragmente", 1, officiel, False, True),
            ("reprise_fragmentee", 1, officiel, True, True),
        ):
            with self.subTest(nom=nom):
                premiere, seconde = self.fiches[1:3]
                termes = ["Atelier K002 Meknès Usinage"]
                if variante:
                    seconde = dict(seconde, nom="ATELIER K002", ville="Meknes")
                    termes.append("ATELIER K002 Meknes Usinage")
                else:
                    seconde = dict(seconde, ville="Meknès")
                fiches = [premiere, seconde]
                self.agent.decider.side_effect = lambda entree: self.decision(entree, ambigus=entree["cibles"])
                self.chemin = self.chemin.with_name(f"{nom}.sqlite3")
                appels = []
                runs = {}
                termes_par_dataset = {}

                def appeler(chemin, entree=None):
                    appels.append(chemin)
                    if entree is not None:
                        self.assertEqual(chemin, f"acts/{ACTEUR}/runs")
                        numero = len(runs) + 1
                        termes_envoyes = [parse_qs(urlsplit(url).query)["q"][0]
                                          for url in entree["queries"].splitlines()]
                        self.assertEqual(termes_envoyes, termes[(numero - 1) * limite:numero * limite])
                        run = dict(self.run, id=f"run-serp-{numero}", defaultDatasetId=f"dataset-serp-{numero}")
                        runs[run["id"]] = run
                        termes_par_dataset[f"datasets/{run['defaultDatasetId']}/items"] = termes_envoyes
                        return {"data": run}
                    url = urlsplit(chemin)
                    if url.path.startswith("actor-runs/"):
                        return {"data": runs[url.path.split("/")[1]]}
                    self.assertIn(url.path, termes_par_dataset)
                    if not lecture_incomplete and parse_qs(url.query)["offset"] == ["0"]:
                        return [{"searchQuery": {"term": terme}, "organicResults": organiques}
                                for terme in termes_par_dataset[url.path]]
                    return []

                with patch.object(client, "appeler", side_effect=appeler):
                    with self.ouvrir() as base:
                        collecter(base, self.campagne, lambda *_: {"fiches": fiches, "suivante": None})
                        dossiers = resoudre(base, self.campagne, [], client, horloge=horloge, limite=limite, agent=self.agent)
                    if lecture_incomplete:
                        self.assertEqual({ref: d["etat_resolution"] for ref, d in dossiers.items()},
                                         {"K002": "incident", "K003": "incident"})
                        lecture_incomplete = False
                        with self.ouvrir() as base:
                            dossiers = resoudre(base, self.campagne, [], client, horloge=horloge, limite=limite, agent=self.agent)
                    if nom in {"resultat_nul", "resultat_sans_titre"}:
                        for dossier in dossiers.values():
                            self.assertEqual(dossier["etat_resolution"], "incident")
                            self.assertEqual(dossier["prochaine_action"], "reprendre")
                            self.assertIsNone(dossier["domaine"])
                            self.assertIsNone(dossier["personne"])
                            ligne, = dossier["preuve"]["lignes"]
                            self.assertEqual(ligne["brut"]["organicResults"], organiques)
                        organiques = officiel
                        with self.ouvrir() as base:
                            dossiers = resoudre(base, self.campagne, [], client, horloge=horloge, limite=limite, agent=self.agent)
                    appels_acquis = list(appels)
                    with self.ouvrir() as base:
                        reprise = resoudre(base, self.campagne, [], client, horloge=horloge, limite=limite, agent=self.agent)

                self.assertEqual(appels.count(f"acts/{ACTEUR}/runs"), 2 // limite)
                self.assertEqual(reprise, dossiers)
                for fiche in fiches:
                    dossier = reprise[fiche["id"]]
                    self.assertEqual(dossier["etat_resolution"], "sans_domaine")
                    self.assertEqual(dossier["motif"], "entreprises_indissociables" if organiques
                                     else "serp_sans_resultat")
                    self.assertEqual(dossier["preuve"]["entree"],
                                     {champ: fiche[champ] for champ in ("nom", "ville", "activite")})
                    self.assertIsNone(dossier["domaine"])
                    self.assertIsNone(dossier["prochaine_action"])
                    self.assertIsNone(dossier["personne"])
                self.assertEqual(appels, appels_acquis)

    def test_collision_du_terme_sur_instantane_groupe_fragmente_et_repris(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter

        cas = (
            ("ambiguite", "Atlas Casablanca Finance Conseil",
             (("Atlas", "Casablanca", "Finance Conseil"), ("Atlas", "Casablanca Finance", "Conseil")),
             "Atlas | Accueil", "Finance Conseil à Casablanca. Casablanca Finance.",
             ("entreprises_indissociables", "entreprises_indissociables")),
            ("attribution_par_ville_et_activite", "Atlas Casablanca Finance Conseil",
             (("Atlas", "Casablanca", "Finance Conseil"), ("Atlas", "Casablanca Finance", "Conseil")),
             "Atlas | Accueil", "Conseil à Casablanca Finance.",
             ("preuves_insuffisantes", "concordance_nom_ville_activite")),
            ("attribution", "Atlas El Jadida Transport",
             (("Atlas", "El Jadida", "Transport"), ("Atlas El", "Jadida", "Transport")),
             "Site officiel d’Atlas", "Transport à El Jadida.",
             ("concordance_nom_ville_activite", "preuves_insuffisantes")),
            ("renvoi_sans_attribution", "Atlas El Jadida Transport",
             (("Atlas", "El Jadida", "Transport"), ("Atlas El", "Jadida", "Transport")),
             "Salon Atlas | Participants", "Transport à El Jadida. Consultez le site officiel d’Atlas El.",
             ("preuves_insuffisantes", "preuves_insuffisantes")),
            ("attribution_avec_descriptif", "Atlas El Jadida Transport",
             (("Atlas", "El Jadida", "Transport"), ("Atlas El", "Jadida", "Transport")),
             "Site officiel d’Atlas, transport à El Jadida", "Bienvenue chez Atlas.",
             ("concordance_nom_ville_activite", "preuves_insuffisantes")),
            ("attribution_second_titulaire", "Atlas El Jadida Transport",
             (("Atlas", "El Jadida", "Transport"), ("Atlas El", "Jadida", "Transport")),
             "Accueil | Atlas El | Site officiel", "Transport à El Jadida.",
             ("preuves_insuffisantes", "concordance_nom_ville_activite")),
            ("ambiguite_titulaire_explicite", "Atlas Casablanca Finance Conseil",
             (("Atlas", "Casablanca", "Finance Conseil"), ("Atlas", "Casablanca Finance", "Conseil")),
             "Accueil | Atlas | Site officiel", "Finance Conseil à Casablanca. Casablanca Finance.",
             ("entreprises_indissociables", "entreprises_indissociables")),
            ("ambiguite_malgre_renvoi", "Atlas Casablanca Finance Conseil",
             (("Atlas", "Casablanca", "Finance Conseil"), ("Atlas", "Casablanca Finance", "Conseil")),
             "Site officiel d’Atlas",
             "Finance Conseil à Casablanca. Casablanca Finance. Consultez le site officiel du Salon Atlas.",
             ("entreprises_indissociables", "entreprises_indissociables")),
            ("ambiguite_avec_descriptif", "Atlas Casablanca Finance Conseil",
             (("Atlas", "Casablanca", "Finance Conseil"), ("Atlas", "Casablanca Finance", "Conseil")),
             "Site officiel d’Atlas, Finance Conseil à Casablanca", "Casablanca Finance.",
             ("entreprises_indissociables", "entreprises_indissociables")),
            ("attribution_par_extrait", "Atlas El Jadida Transport",
             (("Atlas", "El Jadida", "Transport"), ("Atlas El", "Jadida", "Transport")),
             "Accueil", "Site officiel d’Atlas El. Transport à Jadida.",
             ("preuves_insuffisantes", "concordance_nom_ville_activite")),
            ("attribution_apres_exclusion_du_renvoi", "Atlas El Jadida Transport",
             (("Atlas", "El Jadida", "Transport"), ("Atlas El", "Jadida", "Transport")),
             "Site officiel d’Atlas",
             "Transport à El Jadida. Site officiel d’Atlas El. www.atlas-el.ma",
             ("concordance_nom_ville_activite", "preuves_insuffisantes")),
            ("ambiguite_apres_exclusion_du_renvoi", "Atlas Casablanca Finance Conseil",
             (("Atlas", "Casablanca", "Finance Conseil"), ("Atlas", "Casablanca Finance", "Conseil")),
             "Site officiel d’Atlas",
             "Finance Conseil à Casablanca. Casablanca Finance. Site officiel du Salon Atlas. https://salon.ma/",
             ("entreprises_indissociables", "entreprises_indissociables")),
            ("attribution_par_une_mention_introduite", "Atlas El Jadida Transport",
             (("Atlas", "El Jadida", "Transport"), ("Atlas El", "Jadida", "Transport")),
             "Atlas | Accueil", "Bienvenue sur le site officiel d’Atlas El. Transport à El Jadida.",
             ("preuves_insuffisantes", "concordance_nom_ville_activite")),
            ("attribution_par_titulaire_avant_mention", "Atlas El Jadida Transport",
             (("Atlas", "El Jadida", "Transport"), ("Atlas El", "Jadida", "Transport")),
             "Atlas | Accueil", "Atlas El — Site officiel. Transport à El Jadida.",
             ("preuves_insuffisantes", "concordance_nom_ville_activite")),
            ("ambiguite_par_extrait", "Atlas Casablanca Finance Conseil",
             (("Atlas", "Casablanca", "Finance Conseil"), ("Atlas", "Casablanca Finance", "Conseil")),
             "Accueil", "Site officiel d’Atlas. Finance Conseil à Casablanca. Casablanca Finance.",
             ("entreprises_indissociables", "entreprises_indissociables")),
            ("ambiguite_par_une_mention_introduite", "Atlas Casablanca Finance Conseil",
             (("Atlas", "Casablanca", "Finance Conseil"), ("Atlas", "Casablanca Finance", "Conseil")),
             "Accueil", "Bienvenue sur le site officiel d’Atlas. Finance Conseil à Casablanca. Casablanca Finance.",
             ("entreprises_indissociables", "entreprises_indissociables")),
            ("ambiguite_par_titulaire_avant_mention", "Atlas Casablanca Finance Conseil",
             (("Atlas", "Casablanca", "Finance Conseil"), ("Atlas", "Casablanca Finance", "Conseil")),
             "Accueil", "Atlas — Site officiel. Finance Conseil à Casablanca. Casablanca Finance.",
             ("entreprises_indissociables", "entreprises_indissociables")),
        )
        executions = (("groupe", 2, False), ("fragments", 1, False), ("reprise", 1, True))
        for (preuve, terme, identites, titre, extrait, motifs), (nom, limite, lecture_interrompue) in product(
            cas, executions
        ):
            with self.subTest(preuve=preuve, nom=nom):
                fiches = [dict(fiche, nom=raison, ville=ville, activite=activite)
                          for fiche, (raison, ville, activite) in zip(self.fiches[1:3], identites)]
                confirmations = {f["id"]: ("atlas.ma", "S1") for f, motif in zip(fiches, motifs)
                                 if motif == "concordance_nom_ville_activite"}
                ambigus = {f["id"] for f, motif in zip(fiches, motifs) if motif == "entreprises_indissociables"}
                self.agent.decider.reset_mock()
                self.agent.decider.side_effect = lambda entree: self.decision(entree, confirmations, ambigus)
                resultat = {"title": titre, "url": "https://atlas.ma", "description": extrait}
                page = {"searchQuery": {"term": terme}, "organicResults": [resultat]}
                self.chemin = self.chemin.with_name(f"collision-{preuve}-{nom}.sqlite3")
                client = Apify("jeton-de-test")
                runs = {}

                def appeler(chemin, entree=None):
                    if entree is not None:
                        self.assertEqual(chemin, f"acts/{ACTEUR}/runs")
                        url, = entree["queries"].splitlines()
                        self.assertEqual(parse_qs(urlsplit(url).query)["q"], [terme])
                        numero = len(runs) + 1
                        run = dict(self.run, id=f"run-{numero}", defaultDatasetId=f"dataset-{numero}")
                        runs[run["id"]] = run
                        return {"data": run}
                    url = urlsplit(chemin)
                    if url.path.startswith("actor-runs/"):
                        return {"data": runs[url.path.split("/")[1]]}
                    self.assertTrue(url.path.startswith("datasets/"))
                    if lecture_interrompue:
                        if url.path == "datasets/dataset-1/items":
                            return []
                        raise TimeoutError()
                    return [page] if parse_qs(url.query)["offset"] == ["0"] else []

                with patch.object(client, "appeler", side_effect=appeler) as appels:
                    with self.ouvrir() as base:
                        collecter(base, self.campagne, lambda *_: {"fiches": fiches, "suivante": None})
                        dossiers = resoudre(base, self.campagne, [], client, horloge=horloge, limite=limite, agent=self.agent)
                    if lecture_interrompue:
                        self.assertEqual({ref: d["etat_resolution"] for ref, d in dossiers.items()},
                                         {"K002": "incident", "K003": "incident"})
                        self.assertEqual(dossiers["K002"]["motif"], "ligne_serp_absente")
                        self.assertEqual(dossiers["K003"]["motif"], "dataset_serp_a_relire")
                        self.assertEqual(len(runs), 2)
                        lecture_interrompue = False
                        with self.ouvrir() as base:
                            dossiers = resoudre(base, self.campagne, [], client, horloge=horloge, limite=limite, agent=self.agent)
                    appels_acquis = appels.call_count
                    with self.ouvrir() as base:
                        rejoues = resoudre(base, self.campagne, [], client, horloge=horloge, limite=limite, agent=self.agent)
                    self.assertEqual(appels.call_count, appels_acquis)

                self.assertEqual(len(runs), 2 // limite)
                self.assertEqual(rejoues, dossiers)
                self.agent.decider.assert_called_once()
                self.assertCountEqual(dossiers, ["K002", "K003"])
                for fiche, motif in zip(fiches, motifs):
                    dossier = dossiers[fiche["id"]]
                    self.assertEqual(dossier["motif"], motif)
                    self.assertIsNone(dossier["personne"])
                    ligne, = dossier["preuve"]["lignes"]
                    self.assertEqual(ligne["brut"], page)
                    if motif == "concordance_nom_ville_activite":
                        self.assertEqual(dossier["etat_resolution"], "confirme")
                        self.assertEqual(dossier["domaine"], "atlas.ma")
                        self.assertEqual(dossier["source"], resultat["url"])
                        self.assertEqual(dossier["prochaine_action"], "rechercher_personne")
                        self.assertEqual(dossier["preuve"]["concordance"],
                                         {champ: fiche[champ] for champ in ("nom", "ville", "activite")})
                    else:
                        self.assertEqual(dossier["etat_resolution"], "sans_domaine")
                        self.assertIsNone(dossier["domaine"])
                        self.assertIsNone(dossier["source"])
                        self.assertIsNone(dossier["prochaine_action"])
                        self.assertNotIn("sources", dossier["preuve"])

    def test_requete_commune_attend_les_preuves_contradictoires_des_deux_fragments(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter

        premiere = dict(self.fiches[1], nom="Atlas", ville="El Jadida", activite="Transport")
        seconde = dict(self.fiches[2], nom="Atlas El", ville="Jadida", activite="Transport")
        terme = "Atlas El Jadida Transport"
        extraits = ["Atlas, société de transport à El Jadida.", "Atlas El, société de transport à Jadida."]
        pages = [{"searchQuery": {"term": terme}, "organicResults": [
            {"url": "https://atlas.ma", "title": "Site officiel", "description": extrait},
        ]} for extrait in extraits]

        for coupure in (False, True):
            with self.subTest(coupure=coupure):
                self.chemin = self.chemin.with_name(f"fragments-contradictoires-{coupure}.sqlite3")
                client = Apify("jeton-de-test")
                runs = {}
                interrompu = coupure

                def appeler(chemin, entree=None):
                    if entree is not None:
                        numero = len(runs) + 1
                        url, = entree["queries"].splitlines()
                        self.assertEqual(parse_qs(urlsplit(url).query)["q"], [terme])
                        run = dict(self.run, id=f"r{numero}", defaultDatasetId=f"d{numero}")
                        runs[run["id"]] = run
                        return {"data": run}
                    url = urlsplit(chemin)
                    if url.path.startswith("actor-runs/"):
                        return {"data": runs[url.path.split("/")[1]]}
                    if url.path == "datasets/d2/items" and interrompu:
                        raise TimeoutError()
                    numero = int(url.path.split("/")[1][1:])
                    return [pages[numero - 1]] if parse_qs(url.query)["offset"] == ["0"] else []

                def decider(entree):
                    self.assertCountEqual(entree["cibles"], ["K002", "K003"])
                    preuves = entree["preuves"]
                    if len(preuves) == 1:
                        ref = "K002" if preuves["S1"]["extrait"] == extraits[0] else "K003"
                        return self.decision(entree, {ref: ("atlas.ma", "S1")})
                    self.assertCountEqual([preuve["extrait"] for preuve in preuves.values()], extraits)
                    resultat = self.decision(entree, ambigus=entree["cibles"])
                    for decision in resultat["decisions"]:
                        decision["references"] = list(preuves)
                    return resultat

                self.agent.decider.reset_mock()
                self.agent.decider.side_effect = decider

                def reprendre():
                    with self.ouvrir() as base:
                        return resoudre(base, self.campagne, [], client, limite=1, agent=self.agent)

                with patch.object(client, "appeler", side_effect=appeler) as appels:
                    with self.ouvrir() as base:
                        collecter(base, self.campagne,
                                  lambda *_: {"fiches": [premiere, seconde], "suivante": None})
                    dossiers = reprendre()
                    if coupure:
                        self.assertTrue(all(d["domaine"] is None for d in dossiers.values()))
                        self.assertTrue(all(d["prochaine_action"] == "reprendre" for d in dossiers.values()))
                        self.agent.decider.assert_not_called()
                        with self.ouvrir() as base:
                            self.assertEqual(base.execute("SELECT COUNT(*) FROM evaluations_serp").fetchone(), (0,))
                        interrompu = False
                        dossiers = reprendre()
                    appels_acquis = appels.call_count
                    self.assertEqual(reprendre(), dossiers)
                    self.assertEqual(appels.call_count, appels_acquis)

                self.assertEqual(len(runs), 2)
                self.agent.decider.assert_called_once()
                for ref, page in zip(("K002", "K003"), pages):
                    dossier = dossiers[ref]
                    self.assertEqual(dossier["motif"], "entreprises_indissociables")
                    self.assertIsNone(dossier["domaine"])
                    self.assertIsNone(dossier["prochaine_action"])
                    self.assertEqual(dossier["preuve"]["lignes"][0]["brut"], page)
                    self.assertCountEqual(dossier["preuve"]["decision"]["references"], ["S1", "S2"])
                self.assertEqual(dossiers["K002"]["preuve"]["empreinte"], dossiers["K003"]["preuve"]["empreinte"])
                with self.ouvrir() as base:
                    (brutes,), = base.execute("SELECT preuves_brutes FROM evaluations_serp").fetchall()
                self.assertEqual([preuve["lignes"][0]["brut"] for preuve in json.loads(brutes)], pages)

    def test_requete_commune_exclut_la_fiche_couverte_des_fragments_attendus(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter
        from prospection.couverture.lots import executer

        atlas = dict(self.fiches[1], nom="Atlas", ville="El Jadida", activite="Transport")
        autre = dict(self.fiches[2], nom="Atlas El", ville="Jadida", activite="Transport")
        ligne = dict(entreprise="K002", url="https://atlas.ma", titre="Site officiel d’Atlas",
                     extrait="Atlas assure le transport à El Jadida.")
        self.fournisseur.lire_resultats.return_value = [ligne]

        def decider(entree):
            self.assertEqual(list(entree["cibles"]), ["K002"])
            self.assertEqual(entree["autres"]["K003"]["nom"], "Atlas El")
            return self.decision(entree, {"K002": ("atlas.ma", "S1")})

        self.agent.decider.side_effect = decider

        def resoudre_atlas():
            with self.ouvrir() as base:
                return resoudre(base, self.campagne, [], self.fournisseur, agent=self.agent)

        with self.ouvrir() as base:
            collecter(base, self.campagne, lambda *_: {"fiches": [atlas, autre], "suivante": None})
            executer(base, self.campagne["identifiant"], "verification", 1, "verification",
                     lambda _: {"K003": "marie@atlasel.ma"}, 1,
                     lambda *_: {"K003": {"verdict": "accepte"}})

        dossiers = resoudre_atlas()
        self.assertEqual(dossiers["K002"]["domaine"], "atlas.ma")
        self.assertEqual(dossiers["K002"]["prochaine_action"], "rechercher_personne")
        self.assertIsNone(dossiers["K003"]["domaine"])
        self.assertEqual(resoudre_atlas(), dossiers)
        self.agent.decider.assert_called_once()
        self.fournisseur.soumettre.assert_called_once_with(
            ACTEUR, {"K002": {"nom": "Atlas", "ville": "El Jadida", "activite": "Transport"}})
        self.fournisseur.lire_resultats.assert_called_once()

    def test_client_apify_fait_primer_le_titulaire_explicite_sur_l_hote(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter

        fiche = dict(self.fiches[1], nom="Atlas", ville="Tanger", activite="Transport routier")
        terme = "Atlas Tanger Transport routier"
        url = "https://atlas.ma/annuaire/atlas"
        client = Apify("jeton-de-test")
        activite = "Atlas, transport routier à Tanger."
        for cas, titre, extrait, domaine in (
            ("entreprise", "Site officiel d’Atlas", activite, "atlas.ma"),
            ("accueil", "Atlas | Accueil", activite, "atlas.ma"),
            ("descriptif", "Site officiel d’Atlas, transport routier à Tanger",
             "Bienvenue chez Atlas.", "atlas.ma"),
            ("titulaire_apres_deux_points", "Site officiel : Atlas, transport routier à Tanger",
             "Bienvenue chez Atlas.", "atlas.ma"),
            ("nom_plus_long", "Site officiel d’Atlas Transit", activite, None),
            ("contre_exemple_atlas_transit", "Site officiel d’Atlas Transit",
             "Atlas Transit assure le transport routier à Tanger.", None),
            ("nom_plus_long_avec_descriptif", "Site officiel d’Atlas Transit, transport routier à Tanger",
             "Bienvenue chez Atlas Transit.", None),
            ("salon", "Site officiel du Salon Atlas | Annuaire des exposants", f"Exposant : {activite}", None),
            ("salon_sans_libelle_d_annuaire", "Site officiel du Salon Atlas | Participants",
             f"Exposant : {activite}", None),
            ("titulaire_du_salon_sans_annuaire", "Site officiel du Salon Atlas | Fiche exposant Atlas",
             f"Exposant : {activite}", None),
            ("fiche_exposant", "Salon Atlas | Annuaire des exposants | Fiche Atlas",
             "Atlas expose au Salon Atlas. Activité de cet exposant : transport routier à Tanger.", None),
            ("exposant_nomme_en_tete", "Atlas | Annuaire des exposants | Salon Atlas",
             "Atlas expose au Salon Atlas. Activité de cet exposant : transport routier à Tanger.", None),
            ("exposant_invitation", "Atlas | Annuaire des exposants | Salon Atlas",
             "Retrouvez Atlas parmi les exposants du Salon Atlas. Transport routier à Tanger.", None),
            ("liste_des_exposants", "Atlas | Salon Atlas : liste des exposants",
             "Retrouvez Atlas parmi les exposants du Salon Atlas. Transport routier à Tanger.", None),
            ("mention_apres_titulaire", "Atlas Transit – Site officiel", activite, None),
            ("titulaire_deuxieme_segment", "Atlas Transit | Site officiel", activite, None),
            ("tiers_apres_navigation", "Accueil | Atlas Transit | Site officiel", activite, None),
            ("entreprise_apres_navigation", "Accueil | Atlas | Site officiel", activite, "atlas.ma"),
            ("salon_apres_navigation", "Exposants | Salon Atlas | Site officiel", f"Exposant : {activite}", None),
            ("tiers_apres_mention_concordante", "Site officiel d’Atlas | Atlas Transit | Site officiel",
             activite, None),
            ("mention_d_un_tiers", "Atlas | Site officiel de la ville", activite, None),
            ("salon_troisieme_segment", "Atlas | Annuaire des exposants | Site officiel du Salon Atlas",
             activite, None),
            ("extrait_entreprise", "Atlas | Accueil", f"Site officiel de Atlas. {activite}", "atlas.ma"),
            ("extrait_tiers", "Atlas | Accueil", f"Site officiel de Atlas Transit. {activite}", None),
            ("extrait_introduit_entreprise", "Atlas | Accueil",
             f"Bienvenue sur le site officiel d’Atlas. {activite}", "atlas.ma"),
            ("extrait_introduit_tiers", "Atlas | Accueil",
             f"Bienvenue sur le site officiel d’Atlas Transit. {activite}", None),
            ("extrait_introduit_salon", "Atlas | Accueil",
             f"Bienvenue sur le site officiel du Salon Atlas. {activite}", None),
            ("titre_introduit_entreprise", "Atlas | Bienvenue sur le site officiel d’Atlas", activite, "atlas.ma"),
            ("titre_introduit_tiers", "Atlas | Bienvenue sur le site officiel d’Atlas Transit", activite, None),
            ("titre_introduit_tiers_apres_virgule", "Atlas | Bienvenue, site officiel d’Atlas Transit", activite, None),
            ("titre_introduit_salon", "Atlas | Bienvenue sur le site officiel du Salon Atlas", activite, None),
            ("extrait_titulaire_avant_mention", "Atlas | Accueil",
             f"Atlas — Site officiel. {activite}", "atlas.ma"),
            ("extrait_tiers_avant_mention", "Atlas | Accueil",
             f"Atlas Transit — Site officiel. {activite}", None),
            ("extrait_salon_avant_mention", "Atlas | Accueil",
             f"Salon Atlas – Site officiel. {activite}", None),
            ("extrait_tiers_dans_le_meme_segment", "Atlas | Accueil",
             f"Atlas Transit site officiel. {activite}", None),
            ("extrait_mention_dans_une_autre_phrase", "Atlas | Accueil",
             f"Atlas Transit. Site officiel. {activite}", "atlas.ma"),
            ("titulaires_contradictoires", "Site officiel d’Atlas | Site officiel du Salon Atlas",
             activite, None),
            ("titre_et_extrait_contradictoires", "Site officiel d’Atlas",
             f"Site officiel de Atlas Transit. {activite}", None),
            ("mention_redondante", "Site officiel d’Atlas | Site officiel", activite, "atlas.ma"),
        ):
            with self.subTest(cas=cas):
                self.chemin = self.chemin.with_name(f"titulaire-{cas}.sqlite3")
                confirmations = {"K002": (domaine, "S1")} if domaine else {}
                self.agent.decider.side_effect = lambda entree: self.decision(entree, confirmations)
                resultat = {"url": url, "title": titre, "description": extrait}
                page = {"searchQuery": {"term": terme}, "organicResults": [resultat]}

                def appeler(chemin, entree=None):
                    if entree is not None:
                        self.assertEqual(chemin, f"acts/{ACTEUR}/runs")
                        return {"data": self.run}
                    requete = urlsplit(chemin)
                    self.assertEqual(requete.path, "datasets/dataset-serp-1/items")
                    return [page] if parse_qs(requete.query)["offset"] == ["0"] else []

                with self.ouvrir() as base, patch.object(client, "appeler", side_effect=appeler):
                    collecter(base, self.campagne, lambda *_: {"fiches": [fiche], "suivante": None})
                    dossier = resoudre(base, self.campagne, [], client, horloge=horloge, agent=self.agent)["K002"]

                self.assertEqual(dossier["domaine"], domaine)
                self.assertIsNone(dossier["personne"])
                ligne, = dossier["preuve"]["lignes"]
                self.assertEqual(ligne["brut"], resultat)
                if domaine:
                    self.assertEqual(dossier["etat_resolution"], "confirme")
                    self.assertEqual(dossier["source"], url)
                    self.assertEqual(dossier["prochaine_action"], "rechercher_personne")
                else:
                    self.assertEqual(dossier["etat_resolution"], "sans_domaine")
                    self.assertEqual(dossier["motif"], "preuves_insuffisantes")
                    self.assertIsNone(dossier["source"])
                    self.assertNotIn("sources", dossier["preuve"])
                    self.assertIsNone(dossier["prochaine_action"])

    def test_client_apify_conserve_la_fiche_exposant_hors_des_sources_officielles(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter

        fiche = dict(self.fiches[1], nom="Atlas", ville="Tanger", activite="Transport routier")
        terme = "Atlas Tanger Transport routier"
        officiel = {"url": "https://atlas.ma/", "title": "Site officiel d’Atlas",
                    "description": "Transport routier à Tanger."}
        exposant = {
            "url": "https://salon-logistique.ma/exposants/atlas",
            "title": "Fiche exposant Atlas | Salon de la logistique",
            "description": "Atlas expose au salon. Transport routier à Tanger. "
                           "Consultez le site officiel d’Atlas. Son adresse est https://atlas.ma/.",
        }
        lien = dict(exposant, title="Salon de la logistique | Atlas",
                    description="Transport routier à Tanger. Site officiel d’Atlas, https://atlas.ma/.")
        mention = "Transport routier à Tanger. Site officiel d’Atlas."
        renvoi = dict(lien, description=f"{mention} Son adresse est https://atlas.ma/.")
        exposant_sans_invitation = dict(exposant, description=f"{mention} URL : https://atlas.ma/")
        exposant_sans_lien = dict(exposant, description=mention)
        officiel_avec_adresse = dict(officiel, title="Accueil", description=f"{mention} URL : https://atlas.ma/")
        hote_au_nom = dict(lien, url="https://atlas.ma/exposants/atlas", title="Atlas | Transport routier",
                           description="Transport routier à Tanger. Consultez le site officiel d’Atlas. "
                                       "Son adresse est https://atlas-transport.ma/.")
        annuaire = dict(exposant, title="Annuaire des exposants | Salon de la logistique")
        adresses = ("https://atlas.ma/", "URL : www.atlas.ma", "www.atlas.ma")
        variantes = []
        for numero, adresse in enumerate(adresses):
            tiers = dict(lien, description=f"{mention} {adresse}")
            site = dict(officiel, title="Accueil", description=f"{mention} {adresse}")
            variantes.extend((
                (f"{numero}-exposant", [tiers], None),
                (f"{numero}-exposant-puis-site", [tiers, officiel], officiel),
                (f"{numero}-site-puis-exposant", [officiel, tiers], officiel),
                (f"{numero}-site-seul", [site], site),
            ))
        client = Apify("jeton-de-test")
        for cas, lignes, attendu in (
            ("site_seul", [officiel], officiel),
            ("site_avec_adresse_dans_la_phrase_suivante", [officiel_avec_adresse], officiel_avec_adresse),
            ("exposant_seul", [exposant], None),
            ("exposant_puis_site", [exposant, officiel], officiel),
            ("site_puis_exposant", [officiel, exposant], officiel),
            ("exposant_sans_invitation", [exposant_sans_invitation], None),
            ("exposant_sans_invitation_puis_site", [exposant_sans_invitation, officiel], officiel),
            ("site_puis_exposant_sans_invitation", [officiel, exposant_sans_invitation], officiel),
            ("exposant_sans_lien", [exposant_sans_lien], None),
            ("adresse_dans_la_phrase_suivante", [renvoi], None),
            ("lien_externe_sans_invitation", [lien], None),
            ("hote_au_nom_avec_renvoi", [hote_au_nom], None),
            ("annuaire_seul", [annuaire], None),
            *variantes,
        ):
            with self.subTest(cas=cas):
                self.chemin = self.chemin.with_name(f"{cas}.sqlite3")
                confirmations = {fiche["id"]: ("atlas.ma", f"S{lignes.index(attendu) + 1}")} if attendu else {}
                self.agent.decider.side_effect = lambda entree: self.decision(entree, confirmations)
                page = {"searchQuery": {"term": terme}, "organicResults": lignes}

                def appeler(chemin, entree=None):
                    if entree is not None:
                        self.assertEqual(chemin, f"acts/{ACTEUR}/runs")
                        return {"data": self.run}
                    requete = urlsplit(chemin)
                    self.assertEqual(requete.path, "datasets/dataset-serp-1/items")
                    return [page] if parse_qs(requete.query)["offset"] == ["0"] else []

                with self.ouvrir() as base, patch.object(client, "appeler", side_effect=appeler):
                    collecter(base, self.campagne, lambda *_: {"fiches": [fiche], "suivante": None})
                    dossier = resoudre(base, self.campagne, [], client, horloge=horloge, agent=self.agent)[fiche["id"]]

                self.assertEqual([ligne["brut"] for ligne in dossier["preuve"]["lignes"]], lignes)
                self.assertIsNone(dossier["personne"])
                if attendu is not None:
                    self.assertEqual(dossier["etat_resolution"], "confirme")
                    self.assertEqual(dossier["domaine"], "atlas.ma")
                    self.assertEqual(dossier["source"], attendu["url"])
                    self.assertEqual(dossier["prochaine_action"], "rechercher_personne")
                    source, = dossier["preuve"]["sources"]
                    self.assertEqual(source["brut"], attendu)
                else:
                    self.assertEqual(dossier["etat_resolution"], "sans_domaine")
                    self.assertEqual(dossier["motif"], "preuves_insuffisantes")
                    self.assertIsNone(dossier["domaine"])
                    self.assertIsNone(dossier["source"])
                    self.assertIsNone(dossier["prochaine_action"])
                    self.assertNotIn("sources", dossier["preuve"])

    def test_serp_distingue_le_nom_complet_sans_site_kerix(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter

        fiches = [dict(fiche, nom=nom, ville="Rabat", activite="Transport", site=None)
                  for fiche, nom in zip(self.fiches[1:3], ("Atlas", "Atlas Transit"))]
        url = "https://atlas.ma"
        for titulaire, domaine in (("Atlas", "atlas.ma"), ("Atlas Transit", None)):
            with self.subTest(titulaire=titulaire):
                confirmations = {"K002": ("atlas.ma", "S1")} if domaine else {"K003": ("atlas.ma", "S1")}
                self.agent.decider.side_effect = lambda entree: self.decision(entree, confirmations)
                self.chemin = self.chemin.with_name(f"{titulaire}.sqlite3")
                lignes = [dict(entreprise=fiche["id"], url=url, titre=f"{titulaire} | Accueil",
                               extrait=f"{titulaire} assure le transport à Rabat.") for fiche in fiches]
                self.fournisseur.lire_resultats.return_value = lignes
                with self.ouvrir() as base:
                    collecter(base, self.campagne, lambda *_: {"fiches": fiches, "suivante": None})
                    dossiers = resoudre(base, self.campagne, [], self.fournisseur, horloge=horloge, agent=self.agent)

                dossier = dossiers["K002"]
                self.assertEqual(dossier["preuve"]["lignes"], [lignes[0]])
                self.assertIsNone(dossier["personne"])
                self.assertEqual(dossier["domaine"], domaine)
                self.assertEqual(dossier["etat_resolution"], "confirme" if domaine else "sans_domaine")
                self.assertEqual(dossier["source"], url if domaine else None)
                self.assertEqual(dossier["prochaine_action"], "rechercher_personne" if domaine else None)

    def test_preuve_serp_doit_departager_un_homonyme_deja_confirme_par_kerix(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter

        fiches = [
            dict(self.fiches[0], nom="Atlas", ville="Tanger", activite="Transport routier",
                 site="https://atlas.ma"),
            dict(self.fiches[1], nom="Atlas", ville="Tanger", activite="Transport"),
        ]
        for activite, extrait, domaine_attendu in (
            ("Transport", "Transport routier à Tanger", None),
            ("Transport", "Transport à Tanger", None),
            ("Transport maritime", "Transport maritime à Tanger", "atlas-maritime.ma"),
        ):
            with self.subTest(extrait=extrait):
                confirmations = {"K002": (domaine_attendu, "S1")} if domaine_attendu else {}
                self.agent.decider.side_effect = lambda entree: self.decision(entree, confirmations, ("K002",))
                self.chemin = self.chemin.with_name(f"homonyme-{extrait}.sqlite3")
                candidat = {"entreprise": "K002", "url": f"https://{domaine_attendu or 'atlas.ma'}",
                            "titre": "Atlas | Accueil", "extrait": extrait}
                self.fournisseur.reset_mock()
                self.fournisseur.lire_resultats.return_value = [candidat]
                with self.ouvrir() as base:
                    collecter(base, self.campagne, lambda *_: {
                        "fiches": [fiches[0], dict(fiches[1], activite=activite)], "suivante": None,
                    })
                    dossiers = resoudre(base, self.campagne, [], self.fournisseur, horloge=horloge, agent=self.agent)

                self.fournisseur.soumettre.assert_called_once_with(
                    ACTEUR, {"K002": {"nom": "Atlas", "ville": "Tanger", "activite": activite}})
                self.assertEqual(dossiers["K001"]["domaine"], "atlas.ma")
                self.assertEqual(dossiers["K001"]["preuve"]["origine"], "kerix")
                dossier = dossiers["K002"]
                self.assertEqual(dossier["domaine"], domaine_attendu)
                self.assertEqual(dossier["preuve"]["lignes"], [candidat])
                self.assertIsNone(dossier["personne"])
                if domaine_attendu is None:
                    self.assertEqual(dossier["etat_resolution"], "sans_domaine")
                    self.assertEqual(dossier["motif"], "entreprises_indissociables")
                    self.assertIsNone(dossier["prochaine_action"])
                else:
                    self.assertEqual(dossier["etat_resolution"], "confirme")
                    self.assertEqual(dossier["prochaine_action"], "rechercher_personne")

    def test_client_apify_ecarte_le_site_kerix_du_nom_plus_long(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter

        fiches = [
            dict(self.fiches[0], nom="Atlas Transport", ville="Tanger", activite="Transport routier",
                 site="https://www.atlas.ma"),
            dict(self.fiches[1], nom="Atlas", ville="Tanger", activite="Transport routier"),
        ]
        terme = "Atlas Tanger Transport routier"
        titulaire = {"url": "https://atlas.ma/", "title": "Atlas Transport | Accueil",
                     "description": "Atlas Transport exerce le transport routier à Tanger."}
        sous_domaine = dict(titulaire, url="https://contact.atlas.ma/")
        neutre = dict(titulaire, title="Atlas | Accueil", description="Transport routier à Tanger.")
        officiel = {"url": "https://atlas-tanger.ma/", "title": "Site officiel de Atlas",
                    "description": "Transport routier à Tanger."}
        suffixe = dict(officiel, url="https://fauxatlas.ma/")
        client = Apify("jeton-de-test")

        def appeler(chemin, entree=None):
            if entree is not None:
                self.assertEqual(chemin, f"acts/{ACTEUR}/runs")
                url, = entree["queries"].splitlines()
                self.assertEqual(parse_qs(urlsplit(url).query)["q"], [terme])
                return {"data": self.run}
            url = urlsplit(chemin)
            self.assertEqual(url.path, "datasets/dataset-serp-1/items")
            if parse_qs(url.query)["offset"] == ["0"]:
                return [{"searchQuery": {"term": terme}, "organicResults": preuves}]
            return []

        for cas, preuves, domaine_attendu in (
            ("titulaire seul", [titulaire], None),
            ("sous-domaine du titulaire seul", [sous_domaine], None),
            ("nom court seul", [neutre], None),
            ("site officiel seul", [officiel], "atlas-tanger.ma"),
            ("titre officiel avec barre",
             [dict(officiel, title="Site officiel d’Atlas | Transport routier à Tanger")], "atlas-tanger.ma"),
            ("titre officiel avec tiret court",
             [dict(officiel, title="Site officiel d’Atlas - Transport routier à Tanger")], "atlas-tanger.ma"),
            ("titre officiel avec tiret demi-cadratin",
             [dict(officiel, title="Site officiel d’Atlas – Transport routier à Tanger")], "atlas-tanger.ma"),
            ("titre officiel avec tiret cadratin",
             [dict(officiel, title="Site officiel d’Atlas — Transport routier à Tanger")], "atlas-tanger.ma"),
            ("mention officielle après un tiret", [dict(officiel, title="Atlas – Site officiel")], "atlas-tanger.ma"),
            ("mention officielle après une barre", [dict(officiel, title="Atlas | Site officiel")], "atlas-tanger.ma"),
            ("mention officielle d'un tiers", [dict(officiel, title="Atlas | Site officiel de la ville")], None),
            ("titulaire puis site officiel", [titulaire, officiel], "atlas-tanger.ma"),
            ("sous-domaine du titulaire puis site officiel", [sous_domaine, officiel], "atlas-tanger.ma"),
            ("suffixe sans frontière de label", [suffixe], "fauxatlas.ma"),
            ("site officiel puis titulaire", [officiel, titulaire], "atlas-tanger.ma"),
            ("nom court puis site officiel", [neutre, officiel], "atlas-tanger.ma"),
        ):
            with self.subTest(cas=cas):
                confirmations = {"K002": (
                    domaine_attendu, next(f"S{i}" for i, p in enumerate(preuves, 1)
                                         if urlsplit(p["url"]).hostname == domaine_attendu)
                )} if domaine_attendu else {}
                ambigus = () if cas == "mention officielle d'un tiers" else ("K002",)
                self.agent.decider.side_effect = lambda entree: self.decision(entree, confirmations, ambigus)
                self.chemin = self.chemin.with_name(f"{cas}.sqlite3")
                with patch.object(client, "appeler", side_effect=appeler) as appels:
                    with self.ouvrir() as base:
                        collecter(base, self.campagne, lambda *_: {"fiches": fiches, "suivante": None})
                        dossiers = resoudre(base, self.campagne, [], client, horloge=horloge, agent=self.agent)

                self.assertEqual(sum(appel.args[0] == f"acts/{ACTEUR}/runs" for appel in appels.call_args_list), 1)
                self.assertEqual(dossiers["K001"]["domaine"], "atlas.ma")
                self.assertEqual(dossiers["K001"]["preuve"]["origine"], "kerix")
                dossier = dossiers["K002"]
                self.assertEqual(dossier["domaine"], domaine_attendu)
                self.assertIsNone(dossier["personne"])
                self.assertEqual([ligne["brut"] for ligne in dossier["preuve"]["lignes"]], preuves)
                if domaine_attendu is None:
                    self.assertEqual(dossier["etat_resolution"], "sans_domaine")
                    self.assertEqual(dossier["motif"], "preuves_insuffisantes"
                                     if cas == "mention officielle d'un tiers" else "entreprises_indissociables")
                    self.assertIsNone(dossier["prochaine_action"])
                else:
                    self.assertEqual(dossier["etat_resolution"], "confirme")
                    self.assertEqual(dossier["prochaine_action"], "rechercher_personne")
                    self.assertEqual(dossier["source"], f"https://{domaine_attendu}/")
                    source, = [preuve for preuve in preuves if preuve["url"] == dossier["source"]]
                    self.assertEqual([ligne["brut"] for ligne in dossier["preuve"]["sources"]], [source])

    def test_confirmation_serp_ne_reutilise_pas_le_domaine_kerix_d_une_autre_fiche(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter

        fiches = [
            dict(self.fiches[0], nom="Atlas Transport", site="https://www.atlas.ma/"),
            dict(self.fiches[1], nom="Atlas"),
        ]
        for hote in ("atlas.ma", "contact.atlas.ma", "fauxatlas.ma"):
            with self.subTest(hote=hote), closing(sqlite3.connect(":memory:")) as base:
                collecter(base, self.campagne, lambda *_: {"fiches": fiches, "suivante": None})
                ligne = dict(self.officiel, url=f"https://{hote}/", titre="Site officiel d’Atlas")
                self.fournisseur.lire_resultats.return_value = [ligne]
                self.agent.decider.side_effect = lambda entree: self.decision(entree, {"K002": (hote, "S1")})
                dossiers = resoudre(base, self.campagne, [], self.fournisseur, agent=self.agent)
                self.assertEqual(dossiers["K001"]["domaine"], "atlas.ma")
                dossier = dossiers["K002"]
                self.assertIsNone(dossier["personne"])
                self.assertEqual(dossier["preuve"]["lignes"], [ligne])
                if hote == "fauxatlas.ma":
                    self.assertEqual((dossier["domaine"], dossier["prochaine_action"]),
                                     (hote, "rechercher_personne"))
                else:
                    self.assertIsNone(dossier["domaine"])
                    self.assertEqual((dossier["etat_resolution"], dossier["motif"], dossier["prochaine_action"]),
                                     ("incident", "decision_serp_invalide", "reprendre"))

    def test_ligne_sans_url_exploitable_reste_un_incident(self):
        self.fournisseur.lire_resultats.return_value = [
            dict(self.officiel, url="https://[malformee"),
            {"entreprise": "K003", "vide": True},
        ]
        with self.ouvrir() as base:
            dossiers = self.resoudre(base)
        self.assertEqual(dossiers["K002"]["motif"], "ligne_serp_inexploitable")
        self.assertEqual(dossiers["K002"]["prochaine_action"], "reprendre")
        self.assertEqual(dossiers["K003"]["etat_resolution"], "sans_domaine")

    def test_liens_cites_avec_ou_sans_schema_ou_guillemets_francais(self):
        from prospection.couverture.domaines import resoudre

        fiche = dict(self.fiches[1], nom="Atlas", ville="El Jadida", activite="Transport")
        for lien in ("https://atlas.ma", "atlas.ma", "«https://atlas.ma»", "«atlas.ma»."):
            with self.subTest(lien=lien), closing(sqlite3.connect(":memory:")) as base:
                extrait = f"Atlas, transport à El Jadida. Site officiel d’Atlas. Lien : {lien}"
                ligne = dict(self.officiel, url="https://salon.example/exposants/atlas",
                             titre="Fiche exposant Atlas", extrait=extrait)
                self.fournisseur.lire_resultats.return_value = [ligne]
                self.agent.decider.side_effect = lambda entree: self.decision(entree, {"K002": ("atlas.ma", "S1")})
                dossier = resoudre(base, self.campagne, [fiche], self.fournisseur, agent=self.agent)["K002"]
                self.assertEqual((dossier["domaine"], dossier["prochaine_action"]),
                                 ("atlas.ma", "rechercher_personne"))
                self.assertEqual(dossier["source"], ligne["url"])
                self.assertEqual(dossier["preuve"]["lignes"], [ligne])
                self.assertEqual(dossier["preuve"]["decision"]["references"], ["S1"])
                preuve = self.agent.decider.call_args.args[0]["preuves"]["S1"]
                self.assertEqual(preuve["extrait"], extrait)
                self.assertCountEqual(preuve["domaines"], ["atlas.ma", "salon.example"])

    def test_label_final_dns_invalide_dans_kerix_et_dans_un_renvoi_serp(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter

        cas = (("atlas.-ma", "https://atlas.-ma/"), ("atlas.ma-", "https://atlas.ma-/"),
               ("atlas.-ma", "atlas.-ma"), ("atlas.ma-", "atlas.ma-"))
        for hote, lien in cas:
            with self.subTest(lien=lien), closing(sqlite3.connect(":memory:")) as base:
                fiche = dict(self.fiches[1], nom="Atlas", site=f"https://{hote}/")
                ligne = dict(self.officiel, url="https://salon.example/exposants/atlas",
                             extrait=f"Site officiel d’Atlas. Lien : {lien}")
                self.fournisseur.reset_mock()
                self.fournisseur.lire_resultats.return_value = [ligne]
                self.agent.decider.side_effect = lambda entree: self.decision(entree, {"K002": (hote, "S1")})
                collecter(base, self.campagne, lambda *_: {"fiches": [fiche], "suivante": None})
                dossier = resoudre(base, self.campagne, [], self.fournisseur, agent=self.agent)["K002"]
                self.fournisseur.soumettre.assert_called_once()
                self.assertEqual(dossier["motif"], "decision_serp_invalide")
                self.assertIsNone(dossier["domaine"])
                self.assertEqual(dossier["prochaine_action"], "reprendre")
                self.assertEqual(dossier["preuve"]["lignes"], [ligne])

    def test_mention_de_site_officiel_rattachee_a_l_entreprise(self):
        self.fiches[2].update(nom="Atlas")
        self.fournisseur.lire_resultats.return_value = [
            {"entreprise": "K002", "url": "https://salon-industrie.example/exposants/k002",
             "titre": "Salon Industrie – site officiel | Exposant Atelier K002", "extrait": "Usinage à Meknès"},
            {"entreprise": "K003", "url": "https://commune.example/annuaire/atlas",
             "titre": "Site officiel de la commune de Fès | Annuaire des entreprises | Atlas",
             "extrait": "Atlas : Usinage à Fès"},
            {"entreprise": "K004", "url": "https://usinages-du-maroc.example",
             "titre": "Site officiel de l’Atelier K004 | Accueil", "extrait": "Usinage à Meknès"},
        ]
        with self.ouvrir() as base:
            dossiers = self.resoudre(base)

        for ref in ("K002", "K003"):
            with self.subTest(ref=ref):
                dossier = dossiers[ref]
                self.assertIsNone(dossier["domaine"])
                self.assertEqual(dossier["etat_resolution"], "sans_domaine")
                self.assertIsNone(dossier["prochaine_action"])
                self.assertIsNone(dossier["personne"])
        self.assertEqual(dossiers["K004"]["domaine"], "usinages-du-maroc.example")
        self.assertEqual(dossiers["K004"]["prochaine_action"], "rechercher_personne")

    def test_reprise_concurrente_ne_resoumet_pas_les_membres_engages(self):
        autre = Mock(spec_set=["soumettre", "lire_resultats", "rapprocher"])
        autre.rapprocher.return_value = []

        def soumettre(acteur, requetes):
            with self.ouvrir() as reprise:
                dossiers = self.resoudre(reprise, autre)
            self.assertEqual(dossiers["K001"]["etat_resolution"], "confirme")
            for ref in requetes:
                self.assertEqual(dossiers[ref]["prochaine_action"], "rapprocher")
            return self.run

        self.fournisseur.soumettre.side_effect = soumettre
        with self.ouvrir() as base:
            dossiers = self.resoudre(base)
        autre.rapprocher.assert_called_once()
        autre.soumettre.assert_not_called()
        autre.lire_resultats.assert_not_called()
        self.fournisseur.soumettre.assert_called_once()
        self.assertEqual(dossiers["K002"]["etat_resolution"], "confirme")

    def test_selection_sur_instantane_fige_exclut_entreprise_engagee(self):
        from prospection.couverture.domaines import resoudre
        from prospection.couverture.kerix import collecter
        from prospection.couverture.lots import executer

        with self.ouvrir() as base:
            collecter(base, self.campagne, lambda *_: {"fiches": self.fiches, "suivante": None})
            soumission = Mock(side_effect=TimeoutError)
            with self.assertRaises(TimeoutError):
                executer(base, self.campagne["identifiant"], "recherche", 1, "acteur-contact",
                         lambda db: {"K004": "atelier-k004.example"}, 10, soumission)
            autre_fiche = dict(self.fiches[1], id="EXTERIEURE")
            dossiers = resoudre(base, self.campagne, [autre_fiche], self.fournisseur, horloge=horloge, agent=self.agent)

        _, requetes = self.fournisseur.soumettre.call_args.args
        self.assertCountEqual(requetes, ["K002", "K003"])
        self.assertCountEqual(dossiers, ["K001", "K002", "K003", "K004"])
        self.assertEqual(dossiers["K004"]["etat_resolution"], "a_confirmer")

    def test_entree_historique_indisponible_preserve_le_site_kerix_et_suspend_le_post(self):
        from prospection.couverture.lots import cle_historique

        self.fiches = self.fiches[:2]
        client = Apify("jeton-de-test")
        adresses = ["a@exemple.ma", "b@exemple.ma"]
        cle = cle_historique(self.campagne["identifiant"], adresses)
        with self.ouvrir() as base, base:
            base.execute("INSERT INTO runs VALUES (?,?,?)", (cle, "historique", "dataset-historique"))

        entree_indisponible = True
        appels = []

        def appeler(chemin, entree=None):
            appels.append(chemin)
            if chemin == "actor-runs/historique/key-value-store/records/INPUT":
                if entree_indisponible:
                    raise TimeoutError("Lecture de l'entrée historique interrompue")
                return {"emails": adresses}
            if entree is not None:
                self.assertEqual(chemin, f"acts/{ACTEUR}/runs")
                url, = entree["queries"].splitlines()
                self.assertEqual(parse_qs(urlsplit(url).query)["q"], ["Atelier K002 Meknès Usinage"])
                return {"data": self.run}
            self.assertEqual(urlsplit(chemin).path, "datasets/dataset-serp-1/items")
            return []

        with patch.object(client, "appeler", side_effect=appeler):
            with self.ouvrir() as base:
                dossiers = self.resoudre(base, client)
            self.assertEqual(appels, ["actor-runs/historique/key-value-store/records/INPUT"])
            self.assertEqual(dossiers["K001"]["domaine"], "atelier-k001.example")
            self.assertEqual(dossiers["K001"]["preuve"]["origine"], "kerix")
            self.assertEqual(dossiers["K001"]["prochaine_action"], "rechercher_personne")
            self.assertIsNone(dossiers["K002"]["domaine"])
            self.assertIsNone(dossiers["K002"]["personne"])
            self.assertEqual(dossiers["K002"]["etat_resolution"], "incident")
            self.assertEqual(dossiers["K002"]["motif"], "entree_run_historique_indisponible")
            self.assertEqual(dossiers["K002"]["prochaine_action"], "reprendre")

            entree_indisponible = False
            with self.ouvrir() as base:
                reprise = self.resoudre(base, client)

        self.assertEqual(appels.count(f"acts/{ACTEUR}/runs"), 1)
        self.assertEqual(reprise["K001"], dossiers["K001"])
        self.assertEqual(reprise["K002"]["motif"], "ligne_serp_absente")

    def test_decision_agent_validee_journalisee_et_reutilisee_apres_reouverture(self):
        from prospection.couverture.domaines import resoudre

        fiche = dict(self.fiches[1], nom="Atlas", ville="El Jadida", activite="Transport")
        ligne = dict(entreprise=fiche["id"], url="https://salon.example/exposants/atlas",
                     titre="Exposant Atlas", extrait="Transport à El Jadida. Site officiel – Lien : https://atlas.ma/")
        contexte = dict(entreprise=fiche["id"], url="https://registre.example/atlas",
                        titre="Atlas à El Jadida", extrait="Activité déclarée : transport.")
        self.fournisseur.lire_resultats.return_value = [contexte, ligne]
        decision = dict(entreprise=fiche["id"], verdict="confirme", domaine="atlas.ma",
                        references=["S1", "S2"], justification="La fiche cite le site d’Atlas à El Jadida.")
        agent = Mock(spec_set=["modele", "decider"])
        agent.modele = "modele-controle"
        agent.decider.return_value = {"decisions": [dict(decision, references=["source-inventee"])]}

        def executer():
            with self.ouvrir() as base:
                return resoudre(base, self.campagne, [fiche], self.fournisseur, agent=agent)[fiche["id"]]

        invalide = executer()
        self.assertEqual(invalide["etat_resolution"], "incident")
        self.assertEqual(invalide["prochaine_action"], "reprendre")
        self.assertIsNone(invalide["domaine"])
        self.assertEqual(invalide["preuve"]["lignes"], [contexte, ligne])

        agent.decider.return_value = {"decisions": [dict(decision, domaine="domaine-invente.ma")]}
        invente = executer()
        self.assertEqual(invente["motif"], "decision_serp_invalide")
        self.assertIsNone(invente["domaine"])

        agent.decider.side_effect = TimeoutError("Modèle temporairement inaccessible")
        indisponible = executer()
        self.assertEqual(indisponible["motif"], "agent_serp_indisponible")
        self.assertEqual(indisponible["prochaine_action"], "reprendre")
        self.assertIsNone(indisponible["personne"])

        agent.decider.side_effect = None
        agent.decider.return_value = {"decisions": [decision]}
        confirme = executer()
        self.assertEqual(confirme["domaine"], "atlas.ma")
        self.assertEqual(confirme["source"], ligne["url"])
        self.assertEqual(confirme["prochaine_action"], "rechercher_personne")
        self.assertIsNone(confirme["personne"])
        self.assertEqual(confirme["preuve"]["decision"], decision)
        self.assertEqual(confirme["preuve"]["modele"], "modele-controle")
        self.assertTrue(confirme["preuve"]["version_instructions"])
        self.assertTrue(confirme["preuve"]["empreinte"])
        self.assertEqual(executer(), confirme)
        self.assertEqual(agent.decider.call_count, 4)

        agent.modele = "modele-controle-v2"
        agent.decider.return_value = {"decisions": [dict(decision, verdict="preuves_insuffisantes", domaine=None)]}
        abstention = executer()
        self.assertEqual(abstention["preuve"]["modele"], "modele-controle-v2")
        self.assertNotEqual(abstention["preuve"]["empreinte"], confirme["preuve"]["empreinte"])
        self.assertEqual(abstention["motif"], "preuves_insuffisantes")
        self.assertIsNone(abstention["prochaine_action"])
        self.assertEqual(executer(), abstention)
        self.assertEqual(agent.decider.call_count, 5)
        with self.ouvrir() as base:
            evenements = base.execute("SELECT incident, modele FROM evaluations_serp ORDER BY id").fetchall()
        self.assertEqual(evenements, [
            ("decision_serp_invalide", "modele-controle"),
            ("decision_serp_invalide", "modele-controle"),
            ("agent_serp_indisponible", "modele-controle"),
            (None, "modele-controle"),
            (None, "modele-controle-v2"),
        ])
        self.fournisseur.soumettre.assert_called_once()
        self.fournisseur.lire_resultats.assert_called_once()

    def test_reprises_concurrentes_conservent_les_deux_jugements_et_reutilisent_le_premier(self):
        from prospection.couverture.domaines import resoudre

        fiche = dict(self.fiches[1], nom="Atlas", ville="El Jadida", activite="Transport")
        self.fournisseur.lire_resultats.return_value = [
            dict(entreprise="K002", url="https://atlas.ma", titre="Site officiel d’Atlas",
                 extrait="Transport à El Jadida.")]
        confirmation = dict(entreprise="K002", verdict="confirme", domaine="atlas.ma",
                            references=["S1"], justification="Le résultat désigne Atlas à El Jadida.")
        abstention = dict(confirmation, verdict="preuves_insuffisantes", domaine=None,
                          justification="Le résultat ne suffit pas à identifier le titulaire.")
        agent_concurrent = Mock(modele=self.agent.modele)
        agent_concurrent.decider.return_value = {"decisions": [confirmation]}
        dossiers_concurrents = []

        def reprendre(agent):
            with self.ouvrir() as base:
                return resoudre(base, self.campagne, [fiche], self.fournisseur, agent=agent)

        def decider(_):
            dossiers_concurrents.append(reprendre(agent_concurrent))
            return {"decisions": [abstention]}

        self.agent.decider.side_effect = decider
        dossiers = reprendre(self.agent)
        self.assertEqual(dossiers["K002"]["preuve"]["decision"], confirmation)
        self.assertEqual(dossiers_concurrents, [dossiers])
        self.assertEqual(reprendre(self.agent), dossiers)
        self.agent.decider.assert_called_once()
        agent_concurrent.decider.assert_called_once()
        self.fournisseur.soumettre.assert_called_once()
        with self.ouvrir() as base:
            traces = base.execute("SELECT sortie, incident FROM evaluations_serp ORDER BY id").fetchall()
        self.assertEqual([(json.loads(sortie), incident) for sortie, incident in traces],
                         [({"decisions": [confirmation]}, None), ({"decisions": [abstention]}, None)])

    def test_reprises_concurrentes_publient_le_jugement_malgre_un_incident(self):
        from prospection.couverture.domaines import resoudre

        fiche = dict(self.fiches[1], nom="Atlas", ville="El Jadida", activite="Transport")
        confirmation = {"decisions": [dict(entreprise="K002", verdict="confirme", domaine="atlas.ma",
                                          references=["S1"], justification="Atlas à El Jadida.")]}

        for incident_premier in (True, False):
            with self.subTest(incident_premier=incident_premier):
                campagne = dict(self.campagne, identifiant=f"concurrence-{incident_premier}")
                self.fournisseur.reset_mock()
                self.fournisseur.soumettre.return_value = {
                    "id": f"run-{incident_premier}", "defaultDatasetId": f"dataset-{incident_premier}"}
                self.fournisseur.lire_resultats.return_value = [
                    dict(entreprise="K002", url="https://atlas.ma", titre="Site officiel d’Atlas",
                         extrait="Transport à El Jadida.")]
                lecteur = Mock(modele=self.agent.modele)
                concurrent = Mock(modele=self.agent.modele)
                incident = RuntimeError("Modèle indisponible")
                premier_dossier = []

                def reprendre(agent):
                    with self.ouvrir() as base:
                        return resoudre(base, campagne, [fiche], self.fournisseur, agent=agent)["K002"]

                def terminer(_):
                    premier_dossier.append(reprendre(concurrent))
                    if incident_premier:
                        return confirmation
                    raise incident

                if incident_premier:
                    concurrent.decider.side_effect = incident
                else:
                    concurrent.decider.return_value = confirmation
                lecteur.decider.side_effect = terminer
                dossier = reprendre(lecteur)

                if incident_premier:
                    self.assertEqual(premier_dossier[0]["motif"], "agent_serp_indisponible")
                    self.assertEqual(premier_dossier[0]["prochaine_action"], "reprendre")
                else:
                    self.assertEqual(premier_dossier, [dossier])
                self.assertEqual(dossier["domaine"], "atlas.ma")
                self.assertEqual(dossier["prochaine_action"], "rechercher_personne")
                lecteur.decider.assert_called_once()
                concurrent.decider.assert_called_once()
                self.fournisseur.soumettre.assert_called_once()
                with self.ouvrir() as base:
                    traces = base.execute("""SELECT empreinte, incident, reference FROM evaluations_serp
                        WHERE campagne=? ORDER BY id""", (campagne["identifiant"],)).fetchall()
                attendues = [("agent_serp_indisponible", 0), (None, 1)]
                if not incident_premier:
                    attendues.reverse()
                self.assertEqual(traces, [(dossier["preuve"]["empreinte"], *trace) for trace in attendues])

    def test_resultat_serp_repete_preserve_les_lignes_brutes_et_la_source_officielle(self):
        from prospection.couverture.domaines import resoudre

        fiche = dict(self.fiches[1], nom="Atlas", ville="El Jadida", activite="Transport")
        exposant = dict(url="https://salon.example/exposants/atlas", title="Salon du Transport | Atlas",
                        description="Fiche exposant à El Jadida.")
        officiel = dict(url="https://atlas.ma", title="Site officiel d’Atlas", description="Transport à El Jadida.")
        resultats = [exposant, dict(exposant), officiel]
        fournisseur = Apify("jeton-de-test")

        def appeler(chemin, entree=None):
            if entree is not None:
                return {"data": self.run}
            if parse_qs(urlsplit(chemin).query)["offset"] == ["0"]:
                return [{"searchQuery": {"term": "Atlas El Jadida Transport"}, "organicResults": resultats}]
            return []

        self.agent.decider.side_effect = lambda entree: self.decision(entree, {"K002": ("atlas.ma", "S3")})
        with self.ouvrir() as base, patch.object(fournisseur, "appeler", side_effect=appeler) as appels:
            dossier = resoudre(base, self.campagne, [fiche], fournisseur, agent=self.agent)["K002"]
            relu = resoudre(base, self.campagne, [fiche], fournisseur, agent=self.agent)["K002"]

        self.assertEqual(dossier["domaine"], "atlas.ma")
        self.assertEqual(dossier["prochaine_action"], "rechercher_personne")
        self.assertEqual(dossier["source"], officiel["url"])
        self.assertEqual(dossier["preuve"]["decision"]["references"], ["S3"])
        self.assertEqual([ligne["brut"] for ligne in dossier["preuve"]["lignes"]], resultats)
        self.assertEqual([ligne["brut"] for ligne in dossier["preuve"]["sources"]], [officiel])
        self.assertEqual(relu, dossier)
        self.agent.decider.assert_called_once()
        preuves = self.agent.decider.call_args.args[0]["preuves"]
        self.assertEqual({ref: preuve["url"] for ref, preuve in preuves.items()},
                         {"S1": exposant["url"], "S3": officiel["url"]})
        self.assertEqual(sum(appel.args[0] == f"acts/{ACTEUR}/runs" for appel in appels.call_args_list), 1)
