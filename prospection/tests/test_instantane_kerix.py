"""T010 — contrat de collecte et de lecture de l'instantané Kerix (T013).

Le point d'entrée proposé à T013 est collecter(base, campagne, lire_page,
horloge=...). Le lecteur injecté reçoit la rubrique et le curseur de page.
Sur une autre connexion, lire_instantane(base, identifiant) renvoie None
pendant la collecte, puis la rubrique, la date de gel, l'effectif et les fiches.
"""

import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, call
from urllib.parse import urlencode

from prospection.couverture.journal import initialiser
from prospection.tests.fixtures.kerix import domaines, horloge, lecteur_kerix


class InstantaneKerix(unittest.TestCase):
    def setUp(self):
        dossier = self.enterContext(TemporaryDirectory())
        self.chemin = Path(dossier) / "journal.sqlite3"
        with self.ouvrir() as base:
            initialiser(base)
        jeu = domaines()
        self.campagne = dict(jeu["campagne"], mode="kerix", version_graphe="recette-v1")
        self.pages = jeu["pages"]
        self.rubrique = self.campagne["rubrique"]

    def ouvrir(self):
        return closing(sqlite3.connect(self.chemin))

    def lecteur(self, *, interrompre=False):
        lire_curseur = lecteur_kerix(self.pages, interrompre=interrompre)
        return Mock(side_effect=lambda rubrique, curseur: lire_curseur(curseur))

    def verifier_population(self, instantane, *, noms_k002=("Atelier K002",)):
        self.assertIsNotNone(instantane)
        self.assertEqual(instantane["rubrique"], self.rubrique)
        self.assertEqual(instantane["date_gel"], horloge())
        self.assertEqual(instantane["effectif"], 4)
        fiches = instantane["fiches"]
        self.assertCountEqual([fiche["id"] for fiche in fiches], ["K001", "K002", "K003", "K004"])
        for fiche in fiches:
            ref = fiche["id"]
            with self.subTest(fiche=ref):
                self.assertEqual(fiche["fiche"], f"https://kerix.example/fiches/{ref}")
                noms_attendus = noms_k002 if ref == "K002" else (f"Atelier {ref}",)
                self.assertIn(fiche["nom"], noms_attendus)
                self.assertEqual(fiche["ville"], "Meknès")
                self.assertEqual(fiche["activite"], "Usinage")
                site = "https://atelier-k001.example" if ref == "K001" else None
                self.assertEqual(fiche["site"], site)

    def test_lecteur_suit_le_curseur_et_deduplique_par_reference_kerix(self):
        from prospection.couverture.kerix import collecter, lire_instantane

        # Un curseur opaque détecte une pagination qui incrémente un numéro de page.
        seconde = "suite:ateliers"
        # La seconde occurrence conserve la référence Kerix avec un nom différent.
        nom_k002_seconde_page = "Atelier K002 SARL"
        page_suivante = self.pages[2]
        for fiche in page_suivante["fiches"]:
            if fiche["id"] == "K002":
                fiche["nom"] = nom_k002_seconde_page
        self.pages = {
            1: dict(self.pages[1], suivante=seconde),
            seconde: page_suivante,
        }
        lire_page = self.lecteur()
        with self.ouvrir() as base:
            collecter(base, self.campagne, lire_page, horloge=horloge)
        self.assertEqual(lire_page.call_args_list, [call(self.rubrique, 1), call(self.rubrique, seconde)])
        with self.ouvrir() as base:
            self.verifier_population(
                lire_instantane(base, self.campagne["identifiant"]),
                noms_k002=("Atelier K002", nom_k002_seconde_page),
            )

    def test_reprise_apres_erreur_repart_du_curseur_persistant(self):
        from prospection.couverture.kerix import collecter, lire_instantane

        lire_page = self.lecteur(interrompre=True)
        with self.ouvrir() as base:
            with self.assertRaisesRegex(ConnectionError, "Lecture de la deuxième page interrompue"):
                collecter(base, self.campagne, lire_page, horloge=horloge)
        self.assertEqual(lire_page.call_args_list, [call(self.rubrique, 1), call(self.rubrique, 2)])

        # Après réouverture, le lecteur ne sait servir que la page à reprendre.
        pages_restantes = {(self.rubrique, 2): self.pages[2]}
        reprise = Mock(side_effect=lambda rubrique, curseur: pages_restantes[rubrique, curseur])
        with self.ouvrir() as base:
            self.assertIsNone(lire_instantane(base, self.campagne["identifiant"]))
            collecter(base, self.campagne, reprise, horloge=horloge)
        reprise.assert_called_once_with(self.rubrique, 2)
        with self.ouvrir() as base:
            self.verifier_population(lire_instantane(base, self.campagne["identifiant"]))

    def test_gel_publie_leffectif_et_toutes_les_fiches_ensemble(self):
        from prospection.couverture.kerix import collecter, lire_instantane

        identifiant = self.campagne["identifiant"]
        observations = []
        incidents = []
        with self.ouvrir() as base, self.ouvrir() as observateur:
            def observer():
                observations.append(lire_instantane(observateur, identifiant))

            def lire_page(rubrique, curseur):
                self.assertEqual(rubrique, self.rubrique)
                observer()
                self.assertIsNone(observations[-1], f"Gel avant réception de la page {curseur}")
                return self.pages[curseur]

            def observer_entre_instructions(_instruction):
                # sqlite3 ignore les exceptions des callbacks de trace.
                try:
                    observer()
                except Exception as incident:
                    incidents.append(incident)

            # Observer aussi entre les instructions du gel pour détecter une
            # publication partielle validée avant la fin de la collecte.
            base.set_trace_callback(observer_entre_instructions)
            try:
                collecter(base, self.campagne, lire_page, horloge=horloge)
            finally:
                base.set_trace_callback(None)
            final = lire_instantane(observateur, identifiant)

        self.assertEqual(incidents, [])
        self.verifier_population(final)
        self.assertIn(None, observations)
        for visible in observations:
            if visible is not None:
                self.assertEqual(visible, final)

    def test_rubrique_vide_est_figee_et_ne_relit_pas_la_source(self):
        from prospection.couverture.kerix import collecter, lire_instantane

        identifiant = self.campagne["identifiant"]
        lire_vide = Mock(return_value={"fiches": [], "suivante": None})
        with self.ouvrir() as base:
            self.assertIsNone(lire_instantane(base, identifiant))
            collecter(base, self.campagne, lire_vide, horloge=horloge)
        lire_vide.assert_called_once_with(self.rubrique, 1)

        nouvelle_lecture = self.lecteur()
        with self.ouvrir() as base:
            vide = lire_instantane(base, identifiant)
            self.assertIsNotNone(vide)
            self.assertEqual(vide["effectif"], 0)
            self.assertEqual(vide["fiches"], [])
            self.assertEqual(vide["date_gel"], horloge())
            collecter(base, self.campagne, nouvelle_lecture, horloge=lambda: horloge().replace(hour=10))
        nouvelle_lecture.assert_not_called()
        with self.ouvrir() as base:
            self.assertEqual(lire_instantane(base, identifiant), vide)

    def test_page_invalide_ou_cyclique_ne_deplace_pas_le_curseur(self):
        from prospection.couverture.kerix import collecter, lire_instantane

        identifiant = self.campagne["identifiant"]
        fiche_intruse = dict(self.pages[1]["fiches"][0], id="HORS")
        pages_invalides = (
            {"fiches": [fiche_intruse]},
            {"fiches": [fiche_intruse, {"id": "incomplete"}], "suivante": None},
            {"fiches": [fiche_intruse], "suivante": True},
            {"fiches": [fiche_intruse], "suivante": 1},
        )
        for numero, invalide in enumerate(pages_invalides):
            with self.subTest(page=invalide), self.ouvrir() as base:
                lire_page = Mock(side_effect=lambda _, curseur: {1: self.pages[1], 2: invalide}[curseur])
                with self.assertRaises(ValueError):
                    collecter(base, self.campagne, lire_page, horloge=horloge)
                attendus = [call(self.rubrique, 2)]
                if numero == 0:
                    attendus.insert(0, call(self.rubrique, 1))
                self.assertEqual(lire_page.call_args_list, attendus)
                self.assertIsNone(lire_instantane(base, identifiant))

        reprise = Mock(return_value=self.pages[2])
        with self.ouvrir() as base:
            collecter(base, self.campagne, reprise, horloge=horloge)
            self.verifier_population(lire_instantane(base, identifiant))
        reprise.assert_called_once_with(self.rubrique, 2)

    def test_curseur_non_encodable_en_utf8_ne_bloque_pas_la_reprise(self):
        from prospection.couverture.kerix import collecter, lire_instantane

        identifiant = self.campagne["identifiant"]
        pages = dict(self.pages)
        pages[2] = dict(self.pages[2], suivante="suite\ud800")

        def lire(rubrique, curseur):
            urlencode({"curseur": curseur})
            return pages[curseur]

        lire_page = Mock(side_effect=lire)
        with self.ouvrir() as base:
            with self.assertRaises(ValueError):
                collecter(base, self.campagne, lire_page, horloge=horloge)
        self.assertEqual(lire_page.call_args_list, [call(self.rubrique, 1), call(self.rubrique, 2)])

        suivante = "suite:Meknès"
        pages[2] = dict(self.pages[2], suivante=suivante)
        pages[suivante] = {"fiches": [], "suivante": None}
        reprise = Mock(side_effect=lire)
        with self.ouvrir() as base:
            self.assertIsNone(lire_instantane(base, identifiant))
            collecter(base, self.campagne, reprise, horloge=horloge)
            self.verifier_population(lire_instantane(base, identifiant))
        self.assertEqual(reprise.call_args_list, [call(self.rubrique, 2), call(self.rubrique, suivante)])

    def test_fiche_non_encodable_en_utf8_ne_bloque_pas_la_reprise(self):
        from prospection.couverture.kerix import collecter, lire_instantane

        derniere = self.pages[2]
        for champ in ("id", "nom", "ville", "activite", "fiche", "site"):
            with self.subTest(champ=champ):
                identifiant = f"{self.campagne['identifiant']}-{champ}"
                campagne = dict(self.campagne, identifiant=identifiant)
                fiche_invalide = dict(derniere["fiches"][-1], **{champ: "Atelier \ud800"})
                invalide = dict(derniere, fiches=[*derniere["fiches"][:-1], fiche_invalide])
                lire_page = Mock(side_effect=lambda _, curseur: {1: self.pages[1], 2: invalide}[curseur])
                with self.ouvrir() as base:
                    with self.assertRaisesRegex(ValueError, "UTF-8"):
                        collecter(base, campagne, lire_page, horloge=horloge)
                self.assertEqual(lire_page.call_args_list, [call(self.rubrique, 1), call(self.rubrique, 2)])

                reprise = Mock(return_value=derniere)
                with self.ouvrir() as base:
                    self.assertIsNone(lire_instantane(base, identifiant))
                    collecter(base, campagne, reprise, horloge=horloge)
                    self.verifier_population(lire_instantane(base, identifiant))
                reprise.assert_called_once_with(self.rubrique, 2)

    def test_coupure_au_gel_conserve_la_derniere_page_sans_publier(self):
        from prospection.couverture.kerix import collecter, lire_instantane

        identifiant = self.campagne["identifiant"]
        with self.ouvrir() as base:
            with self.assertRaisesRegex(RuntimeError, "Gel interrompu"):
                collecter(base, self.campagne, self.lecteur(),
                          horloge=Mock(side_effect=RuntimeError("Gel interrompu")))

        reprise = Mock(side_effect=AssertionError("Page déjà acquise"))
        with self.ouvrir() as base:
            self.assertIsNone(lire_instantane(base, identifiant))
            collecter(base, self.campagne, reprise, horloge=horloge)
            self.verifier_population(lire_instantane(base, identifiant))
        reprise.assert_not_called()

    def test_refuse_une_autre_rubrique_pour_une_campagne_figee(self):
        from prospection.couverture.kerix import collecter, lire_instantane

        identifiant = self.campagne["identifiant"]
        with self.ouvrir() as base:
            collecter(base, self.campagne, self.lecteur(), horloge=horloge)

        autre = dict(self.campagne, rubrique="https://kerix.example/rubriques/services")
        lire_autre = Mock(return_value={"fiches": [], "suivante": None})
        with self.ouvrir() as base:
            avant = lire_instantane(base, identifiant)
            self.verifier_population(avant)
            with self.assertRaises(ValueError):
                collecter(base, autre, lire_autre, horloge=horloge)
        lire_autre.assert_not_called()
        with self.ouvrir() as base:
            self.assertEqual(lire_instantane(base, identifiant), avant)
