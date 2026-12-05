"""FR-012, FR-013 et SC-004/006/007 à la frontière admission–Twenty."""

import hashlib
import json
import sqlite3
import unittest
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from prospection.admission import traiter_lot
from prospection.couverture.kerix import collecter
from prospection.couverture.lots import executer
from prospection.tests.fixtures.kerix import _crm, _fiche, _personne, _verdict, campagne
from prospection.twenty import ImportTwenty
from prospection.verification import qualifier


LIBELLE_GENERIQUE = "Adresse générique — hors envoi"


def profil(personne, *, linkedin=True):
    prenom, nom = personne["nom"].split()
    ref = personne["entreprise"]
    fiche = _fiche(ref)
    return {**personne, "firstName": prenom, "lastName": nom,
            **({"linkedinUrl": f"https://www.linkedin.com/in/{personne['id'].lower()}"} if linkedin else {}),
            "emails": [{"email": personne["email"]}],
            "currentPosition": [{"companyName": fiche["nom"], "position": personne["fonction"],
                                 "company": {"website": fiche["site"], "kerix": fiche["fiche"]},
                                 "endDate": {"text": "Present"}}]}


def poste_atteste(personne):
    return {"verdict": "correspond", "email": personne["email"],
            "domaine": personne["email"].split("@")[1], "preuve_adresse": "/emails/0/email",
            "preuve_employeur": "/currentPosition/0/company/website"}


class Twenty:
    """Service REST simulé, avec lectures et écritures sur les mêmes fiches."""

    def __init__(self, *fiches):
        self.objets = {"people": {}, "companies": {
            "societe-" + f["id"]: {"id": "societe-" + f["id"], "name": f["nom"],
                                  "domainName": {"primaryLinkUrl": f["site"]},
                                  "externalId": f["id"]}
            for f in fiches}, "campagneEntreprises": {}}
        self.ecritures = []
        self.lectures = []
        self.avant_creation = Mock()
        self.apres_creation = Mock()

    @property
    def personnes(self):
        return self.objets["people"]

    def api(self, methode, chemin, *, params=None, json=None):
        ressource, _, identifiant = chemin.partition("/")
        if methode == "GET":
            self.lectures.append(chemin)
            objets = self.objets.get(ressource, {})
            if identifiant:
                return {"data": {ressource.removesuffix("s"): deepcopy(objets[identifiant])}}
            return {"data": {ressource: deepcopy(list(objets.values()))},
                    "pageInfo": {"hasNextPage": False}}
        self.ecritures.append((methode, chemin, deepcopy(json)))
        objets = self.objets.setdefault(ressource, {})
        if methode == "POST":
            identifiant = (json or {}).get("id") or f"objet-{len(self.ecritures)}"
            if ressource == "people":
                self.avant_creation()
            objets[identifiant] = {**deepcopy(json), "id": identifiant}
            if ressource == "people":
                self.apres_creation(objets[identifiant])
            creation = {"people": "createPerson", "companies": "createCompany",
                        "campagneEntreprises": "createCampagneEntreprise"}[ressource]
            return {"data": {creation: {"id": identifiant}}}
        if methode == "PATCH" and identifiant:
            objets[identifiant].update(deepcopy(json))
            return {"data": deepcopy(objets[identifiant])}
        raise AssertionError((methode, chemin))

    def creations_personnes(self):
        return [charge for methode, chemin, charge in self.ecritures
                if (methode, chemin) == ("POST", "people")]

    def projections(self, campagne, entreprise):
        cle = f"{campagne}/{entreprise}"
        return [ligne for ligne in self.objets["campagneEntreprises"].values()
                if cle in (ligne.get("externalId"), ligne["id"])]


class AdmissionKerix(unittest.TestCase):
    def setUp(self):
        dossier = TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.chemin = Path(dossier.name) / "admission.sqlite"
        self.config = campagne("admission-kerix")
        self.campagne = self.config["identifiant"]
        self.version = hashlib.sha256(json.dumps(self.config, sort_keys=True).encode()).hexdigest()
        self.fiches = [_fiche("K001"), _fiche("K002")]
        self.a = profil(_personne("K001", "A"))
        self.b = profil(_personne("K001", "B"), linkedin=False)
        self.temoin = profil(_personne("K002", "B"))
        self.crm = Twenty(*self.fiches)
        self.apify = Mock(spec_set=["lignes"])
        self.apify.lignes.side_effect = lambda base, cle, acteur, entree: [
            _verdict({"email": adresse}, "valid") for adresse in entree["emails"]]

    def figer(self):
        with closing(self.ouvrir()) as base:
            collecter(base, self.config, lambda *_: {"fiches": self.fiches, "suivante": None})

    def ouvrir(self, chemin=None):
        return sqlite3.connect(chemin or self.chemin, timeout=1)

    def identite(self, personne):
        return personne.get("linkedinUrl", personne["id"])

    def acquis(self, *personnes):
        """Préparer des décisions vérifiées, avec leur version exacte de preuve."""
        self.figer()
        with closing(self.ouvrir()) as base, base:
            for personne, role in personnes:
                identite = self.identite(personne)
                contenu = json.dumps(personne, ensure_ascii=False, sort_keys=True)
                empreinte = hashlib.sha256(contenu.encode()).hexdigest()
                base.execute("INSERT INTO profils VALUES (?,?,?,?)",
                             (self.version, identite, empreinte, contenu))
                qualification = dict(poste_atteste(personne), entreprise=personne["entreprise"],
                                     profil_sha256=empreinte, role=role, source=personne["source"])
                controle = {"verdict": "accepte", "brut": _verdict(personne, "valid")}
                base.execute("INSERT INTO decisions VALUES (?,?,?,?,NULL)",
                             (self.campagne, identite, json.dumps(qualification), json.dumps(controle)))

    def traiter(self, *personnes, chemin=None):
        self.figer()
        with closing(self.ouvrir(chemin)) as base:
            traiter_lot(base, self.campagne, {self.identite(p): p for p in personnes}, self.apify,
                        ImportTwenty(self.crm.api), qualifier, kerix=True, version_profils=self.version)

    def liens(self, chemin=None):
        with closing(self.ouvrir(chemin)) as base:
            return dict(base.execute("""SELECT identite, twenty_id FROM decisions
                WHERE campagne=? AND twenty_id IS NOT NULL""", (self.campagne,)))

    def lots_verification(self):
        return [appel.args[3]["emails"] for appel in self.apify.lignes.call_args_list]

    def assertion_import_unique(self, personne, *, chemin=None):
        identifiant, = self.crm.personnes
        ligne = self.crm.personnes[identifiant]
        self.assertEqual(ligne["companyId"], "societe-" + personne["entreprise"])
        self.assertEqual(ligne["emails"]["primaryEmail"], personne["email"])
        self.assertEqual(self.liens(chemin), {self.identite(personne): identifiant})
        self.assertEqual(len(self.crm.creations_personnes()), 1)
        return ligne

    def test_decideur_deja_verifie_prime_sur_le_repli_verifie(self):
        self.acquis((self.b, "repli"), (self.a, "decideur"))
        self.traiter(self.b, self.a)
        self.traiter(self.a, self.b)
        self.assertEqual(self.lots_verification(), [])
        self.assertEqual([p["emails"]["primaryEmail"] for p in self.crm.creations_personnes()],
                         [self.a["email"]], "Le décideur vérifié doit être le seul importé")
        self.assertion_import_unique(self.a)

    def test_repli_sans_linkedin_sur_preuve_officielle(self):
        self.b["extrait"] += f" Son adresse professionnelle est {self.b['email']}."
        self.acquis((self.b, "repli"))
        self.traiter(self.b)
        self.traiter(self.b)
        ligne = self.assertion_import_unique(self.b)
        self.assertFalse((ligne.get("linkedinLink") or {}).get("primaryLinkUrl"))
        self.assertEqual(self.lots_verification(), [])

    def test_verdict_acquis_sur_une_adresse_d_ancien_employeur_ne_suffit_pas(self):
        # Le verdict SMTP historique reste positif. Le poste cité est désormais clos.
        ancien = deepcopy(self.a)
        ancien["currentPosition"][0]["endDate"] = {"text": "2024"}
        ancien["currentPosition"].extend(self.temoin["currentPosition"])
        ancien["source"] = self.fiches[0]["site"] + "/archives/2024"
        ancien["extrait"] = "Salma Tazi a quitté la direction de l’usine en 2024."
        self.acquis((ancien, "decideur"))
        self.traiter(ancien)
        self.assertEqual(self.lots_verification(), [])
        self.assertEqual(self.crm.creations_personnes(), [],
                         "La délivrabilité acquise ne prouve pas le poste actuel")
        self.assertEqual(self.liens(), {})

    def test_homonyme_du_meme_domaine_sans_preuve_de_la_bonne_entreprise(self):
        # Le groupe partage son domaine entre les deux établissements. Le profil
        # et la page d’équipe désignent K002, alors que la proposition vise K001.
        self.fiches[1]["site"] = self.fiches[0]["site"] + "/etablissement-k002"
        self.crm = Twenty(self.fiches[0])  # K002 n’a pas encore de fiche Twenty.
        homonyme = deepcopy(self.a)
        poste = homonyme["currentPosition"][0]
        poste["companyName"] = self.fiches[1]["nom"]
        poste["company"]["website"] = self.fiches[1]["site"]
        poste["company"]["kerix"] = self.fiches[1]["fiche"]
        homonyme["source"] = self.fiches[0]["site"] + "/meknes/equipe-k002"
        homonyme["extrait"] = "Salma Tazi dirige l’usine d’Atelier K002 à Meknès."
        self.traiter(homonyme)
        self.assertEqual((self.liens(), self.crm.creations_personnes()), ({}, []),
                         "Le nom et le domaine partagé ne rattachent pas la personne à K001")
        self.assertEqual(self.lots_verification(), [])

    def test_generique_projete_hors_envoi_et_entreprise_encore_eligible(self):
        adresse = "contact@atelier-k001.example"
        generique = {**self.a, "email": adresse, "emails": [{"email": adresse}],
                     "source": self.fiches[0]["site"] + "/contact",
                     "extrait": f"Accueil de l’entreprise : {adresse}"}
        self.traiter(generique)
        self.assertEqual(self.liens(), {})
        self.assertEqual(self.crm.personnes, {})
        self.assertEqual(self.lots_verification(), [])
        soumettre = Mock(return_value={})
        with closing(self.ouvrir()) as base:
            executer(base, self.campagne, "recherche", 2, "acteur-profils",
                     lambda _: {"K001": self.a["linkedinUrl"]}, 50, soumettre)
        self.assertEqual([appel.args[1] for appel in soumettre.call_args_list],
                         [{"K001": self.a["linkedinUrl"]}])
        with self.subTest(entreprise="K001"):
            projections = self.crm.projections(self.campagne, "K001")
            self.assertEqual(len(projections), 1, "K001 doit avoir une projection dans cette campagne")
            self.assertEqual(projections[0]["companyId"], "societe-K001")
            projection = json.dumps(projections[0], ensure_ascii=False)
            self.assertIn(adresse, projection, "La boîte de service doit être visible sur K001")
            self.assertIn(LIBELLE_GENERIQUE, projection)
        with self.subTest(entreprise="K002"):
            projection = json.dumps(self.crm.projections(self.campagne, "K002"), ensure_ascii=False)
            self.assertNotIn(adresse, projection)
            self.assertNotIn(LIBELLE_GENERIQUE, projection)

    def test_lien_historique_ambigu_ne_bloque_pas_un_autre_dossier(self):
        self.acquis((self.a, "decideur"), (self.temoin, "repli"))
        for identifiant, societe in (("historique-1", "societe-K001"), ("historique-2", "societe-K002")):
            self.crm.personnes[identifiant] = {
                "id": identifiant, "companyId": societe,
                "linkedinLink": {"primaryLinkUrl": self.a["linkedinUrl"]},
                "emails": {"primaryEmail": self.a["email"]}}
        anciennes = deepcopy(self.crm.personnes)
        for _ in range(2):
            try:
                self.traiter(self.a, self.temoin)
            except ValueError as erreur:
                self.assertRegex(str(erreur), "Collision|ambigu")
        self.assertEqual({cle: self.crm.personnes[cle] for cle in anciennes}, anciennes)
        self.assertNotIn(self.identite(self.a), self.liens())
        self.assertEqual(self.lots_verification(), [])
        with self.subTest(entreprise="K002"):
            self.assertEqual([p["companyId"] for p in self.crm.creations_personnes()], ["societe-K002"],
                             "Le dossier indépendant doit être importé malgré la collision historique")
            temoin, = self.crm.personnes.keys() - anciennes.keys()
            self.assertEqual(self.liens(), {self.identite(self.temoin): temoin})
        with self.subTest(entreprise="K001"):
            # Relire l’écriture d’import et son erreur après fermeture du journal.
            with closing(self.ouvrir()) as base:
                base.row_factory = sqlite3.Row
                import_kerix = base.execute("""SELECT i.* FROM imports_kerix i
                    JOIN decisions d USING (campagne, identite)
                    WHERE i.campagne=? AND i.identite=?
                      AND json_extract(d.qualification, '$.entreprise')=?""",
                    (self.campagne, self.identite(self.a), "K001")).fetchone()
            self.assertIsNotNone(import_kerix, "Le rapprochement de K001 doit laisser un incident")
            erreur = dict(import_kerix).get("erreur") or ""
            self.assertRegex(erreur, r"(?i)ambigu|collision|correspondances multiples",
                             "Le journal doit préciser l’ambiguïté du rapprochement Twenty")

    def test_post_a_reponse_perdue_reconcilie_la_fiche_par_cle_externe(self):
        copie = self.chemin.with_name("avant-traitement-de-la-coupure.sqlite")

        def reponse_perdue(ligne):
            with closing(self.ouvrir()) as journal, closing(self.ouvrir(copie)) as sauvegarde:
                journal.backup(sauvegarde)
            # L’alias LinkedIn est facultatif et peut être retiré dans Twenty.
            ligne.pop("linkedinLink", None)
            raise ConnectionError("Réponse perdue après le POST Twenty")

        self.crm.apres_creation.side_effect = reponse_perdue
        try:
            self.traiter(self.a)
        except ConnectionError:
            pass
        self.crm.apres_creation.side_effect = None
        self.assertEqual(len(self.crm.creations_personnes()), 1, "Le POST a réellement abouti")
        self.assertEqual(self.liens(copie), {})
        identifiant, = self.crm.personnes
        distante = deepcopy(self.crm.personnes[identifiant])
        for concordante in (True, False):
            with self.subTest(cle_concordante=concordante):
                reprise = self.chemin.with_name(f"reprise-{concordante}.sqlite")
                with closing(self.ouvrir(copie)) as journal, closing(self.ouvrir(reprise)) as sauvegarde:
                    journal.backup(sauvegarde)
                self.crm.personnes[identifiant] = deepcopy(distante)
                if not concordante:
                    self.crm.personnes[identifiant]["externalId"] = "autre-identite"
                avant = deepcopy(self.crm.personnes)
                lectures_avant = len(self.crm.lectures)
                try:
                    self.traiter(self.a, chemin=reprise)
                except ValueError as erreur:
                    self.assertRegex(str(erreur), r"(?i)adresse déjà affectée|collision|ambigu")
                self.assertGreater(len(self.crm.lectures), lectures_avant)
                self.assertEqual(self.lots_verification(), [[self.a["email"]]])
                self.assertEqual(len(self.crm.creations_personnes()), 1, "Aucun second POST à la reprise")
                if concordante:
                    self.assertEqual(self.liens(reprise), {self.identite(self.a): identifiant},
                                     "Le journal repris doit recevoir le lien de la fiche réellement créée")
                    self.assertEqual(self.crm.creations_personnes()[0].get("externalId"), _crm(self.a)["externalId"],
                                     "Le POST doit porter la clé externe de l’identité admise")
                else:
                    self.assertEqual(self.crm.personnes, avant)
                    self.assertEqual(self.liens(reprise), {},
                                     "L’adresse seule ne doit établir aucun lien à la reprise du POST")

    def test_adresse_identique_sans_cle_concordante_ni_alias_ne_rapproche_pas(self):
        self.acquis((self.a, "decideur"))
        existante = _crm(self.a)
        existante.update(id="personne-autre", externalId="autre-identite", campaignStatus="désinscrit")
        self.crm.personnes[existante["id"]] = deepcopy(existante)

        for _ in range(2):
            try:
                self.traiter(self.a)
            except ValueError as erreur:
                self.assertRegex(str(erreur), r"(?i)adresse déjà affectée|collision|ambigu")

        self.assertEqual(self.liens(), {}, "L’adresse seule ne doit établir aucun lien local")
        self.assertEqual(self.crm.creations_personnes(), [])
        self.assertEqual(self.crm.personnes, {existante["id"]: existante})
        self.assertEqual(self.lots_verification(), [])

    def test_statuts_et_adresses_existants_preserves_par_rapprochement(self):
        contacts = [(self.b, "envoyé"), (self.temoin, "désinscrit")]
        for personne, statut in contacts:
            # L’identité CRM est prouvée par sa clé d’origine, sans alias LinkedIn.
            existante = _crm(personne)
            existante["campaignStatus"] = statut
            existante["emails"]["additionalEmails"] = ["autre@atelier.example"]
            identifiant = existante["id"]
            self.crm.personnes[identifiant] = deepcopy(existante)
            self.acquis((personne, "repli"))
            with self.subTest(statut=statut):
                self.traiter(personne)
                self.traiter(personne)
                actualisee = self.crm.personnes[identifiant]
                for champ in ("companyId", "campaignStatus", "emails"):
                    self.assertEqual(actualisee[champ], existante[champ])
                self.assertEqual(self.liens().get(self.identite(personne)), identifiant)
                self.assertEqual(self.crm.creations_personnes(), [])
                self.assertEqual(self.lots_verification(), [])

    def test_deux_admissions_concurrentes_ne_creent_qu_une_personne(self):
        self.acquis((self.a, "decideur"))

        def seconde_admission():
            self.crm.avant_creation.side_effect = None
            # Un second client entre pendant le POST, avant que la fiche soit visible.
            self.assertEqual(self.liens(), {})
            self.traiter(self.a)

        self.crm.avant_creation.side_effect = seconde_admission
        self.traiter(self.a)
        self.assertEqual(self.lots_verification(), [])
        self.assertEqual(len(self.crm.creations_personnes()), 1,
                         "La seconde admission est entrée avant le reçu du premier POST")
        self.crm.avant_creation.assert_called_once_with()
        self.assertion_import_unique(self.a)
