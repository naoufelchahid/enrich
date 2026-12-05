"""T018 — décisions locales et dépenses observables de la matrice A/B.

Frontière proposée pour T023 : passages.executer traite les dossiers dont le
domaine est établi et rend, par référence Kerix, le destinataire local,
les observations et la suite du dossier. Le rôle de classement est contrôlé.
Le test observe les démarrages Apify et les réservations dans SQLite.
"""
import json
import sqlite3
import unittest
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from prospection.collecte import Apify
from prospection.couverture import domaines, lots
from prospection.service import traiter_commande_kerix
from prospection.tests.fixtures.kerix import PRIMAIRE, SECONDAIRE, arbitrages, horloge
from prospection.verification import verifier_entreprises


REF = "K001"
TEMOIN = "K002"
PROFIL_A = "https://www.linkedin.com/in/salma-tazi"
MOTEUR_1 = "BounceVerify"
MOTEUR_2 = "NeverBounce"
RECHERCHES = (
    "pipelinelabs~lead-scraper-apollo-zoominfo-lusha-ppe",
    "harvestapi~linkedin-profile-scraper",
    "coregent~work-email-finder",
)


class VerdictsKerix(unittest.TestCase):
    def preparer(self, cas, *, moteur=MOTEUR_2, moteur_run=MOTEUR_2, serp=False, temoin=False):
        self.jeu = arbitrages()[cas]
        self.campagne = self.jeu["campagne"]
        self.identifiant = self.campagne["identifiant"]
        self.a = self.jeu["decouverte"][0]
        self.b = next((p for p in self.jeu["decouverte"] if p.get("id") == f"{REF}-B"), None)
        self.chemin = Path(self.enterContext(TemporaryDirectory())) / "journal.sqlite"
        self.acteurs = {
            "recherche": dict(enumerate(RECHERCHES, 1)),
            "verification": {1: PRIMAIRE, 2: SECONDAIRE},
        }
        self.moteurs = {1: MOTEUR_1, 2: moteur}
        self.moteurs_runs = {PRIMAIRE: MOTEUR_1, SECONDAIRE: moteur_run}
        decouverte = [
            dict(p, employeur="Atelier K001", linkedinUrl=PROFIL_A) if p is self.a
            else dict(p, employeur="Atelier K001") if "id" in p else p
            for p in self.jeu["decouverte"]
        ]
        self.rangs = list(self.jeu["classement"])
        self.lignes = {
            PRIMAIRE: self.jeu["verification_1"],
            SECONDAIRE: self.jeu["verification_2"],
            RECHERCHES[0]: decouverte,
            RECHERCHES[1]: [],
            RECHERCHES[2]: [],
        }
        fiches = [dict(self.jeu["fiche"], site=None) if serp else self.jeu["fiche"]]
        if temoin:
            self.autre = dict(
                self.a, entreprise=TEMOIN, id="K002-A", nom="Nora Ali",
                email="nora.ali@atelier-k002.example", employeur="Atelier K002",
                source="https://atelier-k002.example/equipe",
                extrait="Nora Ali dirige actuellement la production chez Atelier K002.",
                linkedinUrl="https://www.linkedin.com/in/nora-ali",
            )
            fiches.append(dict(self.jeu["fiche"], id=TEMOIN, nom="Atelier K002",
                               fiche="https://kerix.example/fiches/K002",
                               site="https://atelier-k002.example"))
            decouverte.append(self.autre)
            self.rangs.append(dict(self.rangs[0], entreprise=TEMOIN, candidat=self.autre["id"],
                                   source=self.autre["source"]))

        self.posts = []
        self.runs = {}
        apify = Apify("jeton-de-recette")
        apify.appeler = Mock(side_effect=self.repondre)
        self.apify = apify
        if serp:
            self.lignes[domaines.ACTEUR] = [{
                "searchQuery": {"term": "Atelier K001 Meknès Usinage"},
                "organicResults": [{
                    "url": self.jeu["fiche"]["site"], "title": "Atelier K001",
                    "description": "Atelier K001 — Usinage à Meknès.",
                }],
            }]
        with self.ouvrir() as base:
            vue = traiter_commande_kerix(
                base, self.identifiant, dict(self.campagne, action="lancer"),
                lire_page=lambda *_: {"fiches": fiches, "suivante": None},
                fournisseur_serp=apify,
                agent_serp=Mock(modele="serp-recette", **{"decider.side_effect": self.confirmer_domaine}),
                horloge=horloge,
            )
        domaines_attendus = ["atelier-k001.example", "atelier-k002.example"] if temoin else ["atelier-k001.example"]
        self.assertCountEqual([d["domaine"] for d in vue["dossiers"]], domaines_attendus)

    def ouvrir(self):
        return closing(sqlite3.connect(self.chemin))

    def confirmer_domaine(self, entree):
        reference, = entree["preuves"]
        return {"decisions": [{
            "entreprise": REF, "verdict": "confirme", "domaine": "atelier-k001.example",
            "references": [reference], "justification": "Le site désigne l’atelier à Meknès.",
        }]}

    def repondre(self, chemin, donnees=None):
        url = urlsplit(chemin)
        morceaux = url.path.split("/")
        if len(morceaux) == 3 and morceaux[0] == "acts" and morceaux[2] == "runs" and donnees is not None:
            acteur = morceaux[1]
            identifiant = f"run-{len(self.posts) + 1}"
            dataset = f"dataset-{identifiant}"
            self.posts.append((acteur, deepcopy(donnees)))
            run = {"id": identifiant, "defaultDatasetId": dataset, "status": "SUCCEEDED"}
            if self.moteurs_runs.get(acteur) is not None:
                run["moteur"] = self.moteurs_runs[acteur]
            self.runs[identifiant] = (run, deepcopy(donnees), deepcopy(self.lignes.get(acteur, [])))
            return {"data": deepcopy(run)}
        if morceaux[0] == "actor-runs" and morceaux[1] in self.runs:
            run, entree, _ = self.runs[morceaux[1]]
            return {"data": deepcopy(run)} if len(morceaux) == 2 else deepcopy(entree)
        if morceaux[0] == "datasets" and morceaux[2:] == ["items"]:
            _, _, lignes = self.runs[morceaux[1].removeprefix("dataset-")]
            return deepcopy(lignes) if parse_qs(url.query)["offset"] == ["0"] else []
        self.fail(f"Appel Apify inattendu ({chemin})")

    def classer(self, entree):
        candidatures = {c["id"] for dossier in entree["entreprises"] for c in dossier["candidats"]}
        return {"classement": [rang for rang in self.rangs if rang["candidat"] in candidatures]}

    def executer(self):
        from prospection.couverture.passages import executer

        with self.ouvrir() as base:
            return executer(base, self.campagne, self.apify, agent=Mock(side_effect=self.classer),
                            acteurs=self.acteurs, moteurs=self.moteurs, horloge=horloge)

    def verifier_parcours(self, *, verification, recherches=(1,), serp=False):
        """Comparer les POST et les réservations réellement liées aux runs."""
        attendus = [domaines.ACTEUR] if serp else []
        if 1 in recherches:
            attendus.append(RECHERCHES[0])
        if 1 in verification:
            attendus.append(PRIMAIRE)
        attendus.extend(RECHERCHES[n - 1] for n in recherches if n > 1)
        if 2 in verification:
            attendus.append(SECONDAIRE)
        self.assertEqual([acteur for acteur, _ in self.posts], attendus)

        for numero, acteur in enumerate((PRIMAIRE, SECONDAIRE), 1):
            membres = verification.get(numero)
            appels = [entree for nom, entree in self.posts if nom == acteur]
            if membres is None:
                self.assertEqual(appels, [])
            else:
                entree, = appels
                self.assertCountEqual(entree["emails"], membres.values())
                if numero == 2:
                    self.assertEqual(entree.get("provider"), self.moteurs[numero].casefold())

        with self.ouvrir() as base:
            reserves = base.execute("""
                SELECT e.entreprise, e.famille, e.passage, e.valeur, r.run, l.acteur
                FROM entrees_lots_kerix e
                JOIN lots_kerix l ON l.id=e.lot
                JOIN runs r ON r.cle=l.id
                WHERE e.campagne=?
                """, (self.identifiant,)).fetchall()
        self.assertCountEqual(
            [(ref, numero, adresse) for ref, famille, numero, adresse, _, _ in reserves
             if famille == "verification"],
            [(ref, numero, adresse) for numero, membres in verification.items()
             for ref, adresse in membres.items()],
        )
        self.assertCountEqual(
            [(famille, numero, acteur) for ref, famille, numero, _, _, acteur in reserves
             if ref == REF and famille != "verification"],
            [("recherche", n, RECHERCHES[n - 1]) for n in recherches]
            + ([("serp", 1, domaines.ACTEUR)] if serp else []),
        )
        for _, famille, _, adresse, run, acteur in reserves:
            if famille == "verification":
                self.assertIn(adresse, dict(self.posts)[acteur]["emails"])
                self.assertEqual(self.runs[run][1], dict(self.posts)[acteur])

    def destinataire(self, dossiers, attendu, *, ref=REF, role=None):
        retenu = dossiers[ref]["destinataire"]
        if attendu is None:
            self.assertIsNone(retenu)
        else:
            self.assertEqual(retenu["email"], attendu["email"])
            self.assertEqual(retenu["role"], role)

    def observations(self, dossiers, attendues, *, ref=REF):
        self.assertCountEqual(
            [(o["acteur"], o["moteur"], o["brut"]) for o in dossiers[ref]["observations"]],
            attendues,
        )

    def second_avis(self, *, dernier=None, moteur_effectif=MOTEUR_2):
        dossiers = self.executer()
        self.verifier_parcours(verification={1: {REF: self.a["email"]}, 2: {REF: self.a["email"]}},
                               recherches=(1, 2, 3))
        self.destinataire(dossiers, dernier, role="decideur")
        self.observations(dossiers, [
            (PRIMAIRE, MOTEUR_1, self.lignes[PRIMAIRE][0]),
            (SECONDAIRE, moteur_effectif, next(iter(self.lignes[SECONDAIRE]), None)),
        ])
        return dossiers

    def test_a_accepte_arrete_les_depenses_meme_avec_b_en_reserve(self):
        self.preparer("accepte")
        dossiers = self.executer()
        self.verifier_parcours(verification={1: {REF: self.a["email"]}})
        self.destinataire(dossiers, self.a, role="decideur")
        self.destinataire(self.executer(), self.a, role="decideur")
        self.verifier_parcours(verification={1: {REF: self.a["email"]}})

    def test_b_seul_au_dernier_passage_sans_recherche_de_repli(self):
        for cas in ("invalide", "avec_reserve"):
            with self.subTest(premier=cas):
                self.preparer(cas)
                dossiers = self.executer()
                verification = {1: {REF: self.a["email"]}, 2: {REF: self.b["email"]}}
                self.verifier_parcours(verification=verification)
                self.destinataire(dossiers, self.b, role="repli")
                self.destinataire(self.executer(), self.b, role="repli")
                self.verifier_parcours(verification=verification)

    def test_b_trouve_a_la_troisieme_recherche_prime_sur_un_second_avis_pour_a(self):
        self.preparer("avec_reserve")
        decouverte = self.lignes[RECHERCHES[0]]
        candidat_b = next(p for p in decouverte if p.get("id") == self.b["id"])
        decouverte.remove(candidat_b)
        self.lignes[RECHERCHES[2]].append(candidat_b)

        dossiers = self.executer()
        verification = {1: {REF: self.a["email"]}, 2: {REF: self.b["email"]}}
        self.verifier_parcours(verification=verification, recherches=(1, 2, 3))
        self.destinataire(dossiers, self.b, role="repli")
        self.destinataire(self.executer(), self.b, role="repli")
        self.verifier_parcours(verification=verification, recherches=(1, 2, 3))

    def test_sans_b_le_second_avis_independant_positive_a_et_atteint_les_plafonds_hors_serp(self):
        self.preparer("independant", serp=True)
        dossiers = self.executer()
        verification = {1: {REF: self.a["email"]}, 2: {REF: self.a["email"]}}
        self.verifier_parcours(verification=verification, recherches=(1, 2, 3), serp=True)
        self.destinataire(dossiers, self.a, role="decideur")
        relus = self.executer()
        self.destinataire(relus, self.a, role="decideur")
        self.observations(relus, [
            (PRIMAIRE, MOTEUR_1, self.lignes[PRIMAIRE][0]),
            (SECONDAIRE, MOTEUR_2, self.lignes[SECONDAIRE][0]),
        ])
        self.assertCountEqual([(o["moteur"], o["verdict"] == "accepte") for o in relus[REF]["observations"]],
                              [(MOTEUR_1, False), (MOTEUR_2, True)])
        self.verifier_parcours(verification=verification, recherches=(1, 2, 3), serp=True)

    def test_a_invalide_sans_alternative_n_est_pas_resoumis(self):
        self.preparer("invalide")
        self.lignes[RECHERCHES[0]].remove(
            next(p for p in self.lignes[RECHERCHES[0]] if p.get("id") == self.b["id"])
        )
        dossiers = self.executer()
        self.verifier_parcours(verification={1: {REF: self.a["email"]}}, recherches=(1, 2, 3))
        self.destinataire(dossiers, None)

    def test_dernier_verdict_indetermine_clot_le_parcours(self):
        self.preparer("indetermine")
        dossier = self.second_avis()[REF]
        self.assertTrue(dossier["motif"].strip())
        self.assertEqual(dossier["prochaine_action"], "aucune")
        self.assertEqual(self.executer()[REF], dossier)
        self.verifier_parcours(verification={1: {REF: self.a["email"]}, 2: {REF: self.a["email"]}},
                               recherches=(1, 2, 3))

    def test_ligne_absente_laisse_le_temoin_avancer_et_b_prend_le_repli(self):
        self.preparer("avec_reserve", temoin=True)
        self.lignes[PRIMAIRE] = [dict(self.lignes[SECONDAIRE][0], email=self.autre["email"],
                                     acteur=PRIMAIRE, moteur=MOTEUR_1,
                                     preuve_individuelle={"email": self.autre["email"], "smtp": "250 OK"})]
        dossiers = self.executer()
        self.verifier_parcours(
            verification={1: {REF: self.a["email"], TEMOIN: self.autre["email"]},
                          2: {REF: self.b["email"]}},
        )
        self.destinataire(dossiers, self.b, role="repli")
        self.destinataire(dossiers, self.autre, ref=TEMOIN, role="decideur")
        self.observations(dossiers, [(PRIMAIRE, MOTEUR_1, None),
                                     (SECONDAIRE, MOTEUR_2, self.lignes[SECONDAIRE][0])])

    def test_ligne_finale_absente_ou_dupliquee_ne_donne_aucune_admission(self):
        for dupliquee in (False, True):
            with self.subTest(dupliquee=dupliquee):
                self.preparer("independant")
                ligne, = self.lignes[SECONDAIRE]
                self.lignes[SECONDAIRE] = [ligne, deepcopy(ligne)] if dupliquee else []
                dossiers = self.executer()
                self.verifier_parcours(verification={1: {REF: self.a["email"]}, 2: {REF: self.a["email"]}},
                                       recherches=(1, 2, 3))
                self.destinataire(dossiers, None)
                dossier = dossiers[REF]
                self.assertTrue(dossier["motif"].strip())
                if not dupliquee:
                    self.observations(dossiers, [(PRIMAIRE, MOTEUR_1, self.lignes[PRIMAIRE][0]),
                                                 (SECONDAIRE, MOTEUR_2, None)])

    def test_les_risques_disqualifient_un_resultat_positif(self):
        for risque in ("is_disposable", "is_free_provider", "is_role_based", "is_personal"):
            with self.subTest(risque=risque):
                self.preparer("independant")
                self.lignes[SECONDAIRE][0][risque] = True
                self.second_avis()

    def test_catch_all_exige_une_preuve_de_la_boite_soumise(self):
        for preuve in ("absente", "autre_boite", "individuelle", "individuelle_jetable"):
            with self.subTest(preuve=preuve):
                self.preparer("catch_all")
                ligne, = self.lignes[SECONDAIRE]
                if preuve != "absente":
                    ligne["preuve_individuelle"] = {
                        "email": "lina.idrissi@atelier-k001.example" if preuve == "autre_boite" else self.a["email"],
                        "smtp": "250 OK",
                    }
                if preuve == "individuelle_jetable":
                    ligne["is_disposable"] = True
                self.second_avis(dernier=self.a if preuve == "individuelle" else None)

    def test_premier_verificateur_reconnait_la_preuve_individuelle_catch_all(self):
        self.preparer("accepte")
        ligne, = self.lignes[PRIMAIRE]
        ligne["is_catch_all"] = True
        with self.ouvrir() as base:
            controle = verifier_entreprises(self.apify, base, self.identifiant, {REF: self.a["email"]})
        self.verifier_parcours(verification={1: {REF: self.a["email"]}}, recherches=())
        self.assertEqual(controle[REF]["brut"], ligne)
        self.assertEqual(controle[REF]["verdict"], "accepte")

    def test_premier_verificateur_ecarte_le_risque_personnel_sur_une_ligne_positive(self):
        self.preparer("accepte", temoin=True)
        ligne, = self.lignes[PRIMAIRE]
        ligne["is_personal"] = True
        membres = {REF: self.a["email"], TEMOIN: self.autre["email"]}
        with self.ouvrir() as base:
            controles = verifier_entreprises(self.apify, base, self.identifiant, membres)
        self.verifier_parcours(verification={1: membres}, recherches=())
        self.assertIsNone(controles[TEMOIN]["brut"])
        self.assertNotEqual(controles[TEMOIN]["verdict"], "accepte")
        self.assertEqual(controles[REF]["brut"], ligne)
        self.assertEqual(controles[REF]["verdict"], "rejete")

    def test_moteur_inconnu_ou_identique_bloque_avant_le_post_secondaire(self):
        for moteur in (None, MOTEUR_1):
            with self.subTest(configuration=moteur):
                # Le résultat serait positif et distinct : seul le contrôle précoce peut empêcher le POST.
                self.preparer("independant", moteur=moteur)
                dossiers = self.executer()
                self.verifier_parcours(verification={1: {REF: self.a["email"]}}, recherches=(1, 2, 3))
                self.destinataire(dossiers, None)
                self.observations(dossiers, [(PRIMAIRE, MOTEUR_1, self.lignes[PRIMAIRE][0])])
                self.assertTrue(dossiers[REF]["motif"].strip())
                self.assertEqual(dossiers[REF]["prochaine_action"], "reprendre")

    def test_moteur_effectif_inconnu_ou_identique_invalide_le_second_avis_apres_le_post(self):
        for moteur in (None, MOTEUR_1):
            with self.subTest(effectif=moteur):
                self.preparer("independant", moteur_run=moteur)
                ligne, = self.lignes[SECONDAIRE]
                ligne["moteur"] = moteur
                dossiers = self.second_avis(moteur_effectif=moteur)
                self.assertTrue(dossiers[REF]["motif"].strip())
                self.assertEqual(dossiers[REF]["prochaine_action"], "reprendre")

    def test_contradiction_conserve_les_deux_verdicts_et_exclut_a(self):
        self.preparer("contradiction")
        positif, = self.jeu["observations_anterieures"]
        negatif, = self.lignes[PRIMAIRE]
        adresse = self.a["email"]
        with self.ouvrir() as base, base:
            base.execute("INSERT INTO rattachements_kerix VALUES (?,?,?,?)",
                         (self.identifiant, REF, adresse, self.a["id"]))
            for numero, ligne, verdict in ((1, negatif, "rejete"), (2, positif, "accepte")):
                # Deux runs déjà payés. Le second avait été groupé avec un autre membre.
                adresses = [adresse] if numero == 1 else ["autre@hors.example", adresse]
                cle = lots.cle_historique(self.identifiant, adresses)
                run = f"run-historique-{numero}"
                base.execute("INSERT INTO runs VALUES (?,?,?)", (cle, run, f"dataset-{run}"))
                base.execute("""
                    INSERT INTO entrees_verification_historique
                        (campagne, cle, adresse, entreprise, resultat) VALUES (?,?,?,?,?)
                    """, (self.identifiant, cle, adresse, REF, json.dumps({
                        "verdict": verdict, "brut": ligne, "acteur": ligne["acteur"],
                        "moteur": ligne["moteur"],
                    })))
        dossiers = self.executer()
        self.destinataire(dossiers, None)
        self.observations(dossiers, [(PRIMAIRE, MOTEUR_1, negatif), (SECONDAIRE, MOTEUR_2, positif)])
        self.assertCountEqual([(o["moteur"], o["verdict"]) for o in dossiers[REF]["observations"]],
                              [(MOTEUR_1, "rejete"), (MOTEUR_2, "accepte")])
        self.assertEqual(dossiers[REF]["motif"], "verdicts_contradictoires")
        self.assertFalse(any(acteur in (PRIMAIRE, SECONDAIRE) for acteur, _ in self.posts))
