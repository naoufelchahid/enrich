"""Migrations additives du journal. Chaque entrée de MIGRATIONS ajoute une version."""
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from contextlib import contextmanager

# Version 1. Les journaux historiques peuvent contenir seulement les tables
# des étapes déjà exécutées. Leurs clés et l'ordre des colonnes sont conservés.
MIGRATIONS = (
    (
        """CREATE TABLE IF NOT EXISTS runs(
            cle TEXT PRIMARY KEY, run TEXT, dataset TEXT)""",
        """CREATE TABLE IF NOT EXISTS profils(
            campagne TEXT, url TEXT, version TEXT, contenu TEXT,
            PRIMARY KEY(campagne, url, version))""",
        """CREATE TABLE IF NOT EXISTS decisions(
            campagne TEXT, identite TEXT, qualification TEXT, verification TEXT,
            twenty_id TEXT, PRIMARY KEY(campagne, identite))""",
        """CREATE TABLE IF NOT EXISTS simulations(cle TEXT PRIMARY KEY, contenu TEXT)""",
        """CREATE TABLE IF NOT EXISTS creneaux(
            campagne TEXT, slot TEXT, PRIMARY KEY(campagne, slot))""",
        """CREATE TABLE IF NOT EXISTS expeditions(
            campagne TEXT, personne TEXT, adresse TEXT, charge TEXT, etat TEXT, recu TEXT, date TEXT,
            PRIMARY KEY(campagne, personne), UNIQUE(campagne, adresse))""",
        """CREATE TABLE campagnes_kerix(
            identifiant TEXT PRIMARY KEY NOT NULL,
            version_graphe TEXT NOT NULL,
            rubrique TEXT NOT NULL,
            brief TEXT NOT NULL CHECK(json_valid(brief)),
            empreinte_brief TEXT NOT NULL,
            recherche_metier TEXT NOT NULL CHECK(json_valid(recherche_metier)),
            creneau TEXT NOT NULL CHECK(json_valid(creneau)))""",
    ),
    (
        """CREATE TABLE lots_kerix(
            id TEXT PRIMARY KEY NOT NULL, acteur TEXT NOT NULL,
            etat TEXT NOT NULL CHECK(etat IN ('reserve', 'incertain', 'applique')))""",
        """CREATE TABLE entrees_lots_kerix(
            lot TEXT NOT NULL REFERENCES lots_kerix(id),
            campagne TEXT NOT NULL, entreprise TEXT NOT NULL,
            famille TEXT NOT NULL, passage INTEGER NOT NULL,
            valeur TEXT NOT NULL, adresse TEXT, resultat TEXT CHECK(resultat IS NULL OR json_valid(resultat)),
            PRIMARY KEY(campagne, entreprise, famille, passage),
            CHECK((famille='serp' AND passage=1)
               OR (famille='recherche' AND passage BETWEEN 1 AND 3)
               OR (famille='verification' AND passage BETWEEN 1 AND 2)),
            CHECK(famille!='verification' OR (adresse IS NOT NULL AND adresse=valeur)))""",
        "CREATE UNIQUE INDEX membres_par_lot ON entrees_lots_kerix(lot, entreprise)",
    ),
    (
        """CREATE TABLE collecte_historique_kerix(
            campagne TEXT PRIMARY KEY NOT NULL, version_profils TEXT NOT NULL)""",
    ),
    (
        """CREATE TABLE entrees_verification_historique(
            campagne TEXT NOT NULL, cle TEXT NOT NULL, adresse TEXT NOT NULL,
            PRIMARY KEY(campagne, cle, adresse))""",
    ),
    ("ALTER TABLE entrees_verification_historique ADD COLUMN entreprise TEXT",),
    ("""CREATE TABLE imports_kerix(
        campagne TEXT NOT NULL, identite TEXT NOT NULL, version TEXT NOT NULL,
        etat TEXT NOT NULL CHECK(etat IN ('reserve','incertain')),
        PRIMARY KEY(campagne,identite))""",),
    (
        "ALTER TABLE entrees_lots_kerix ADD COLUMN identite TEXT",
        """CREATE TABLE rattachements_kerix(
            campagne TEXT NOT NULL, entreprise TEXT NOT NULL, adresse TEXT NOT NULL, identite TEXT NOT NULL,
            PRIMARY KEY(campagne,identite))""",
    ),
    ("""ALTER TABLE entrees_verification_historique ADD COLUMN resultat TEXT
        CHECK(resultat IS NULL OR json_valid(resultat))""",),
    (
        """CREATE TABLE pagination_kerix(
            campagne TEXT PRIMARY KEY NOT NULL, rubrique TEXT NOT NULL,
            curseur TEXT, date_gel TEXT, effectif INTEGER,
            CHECK((date_gel IS NULL AND effectif IS NULL)
               OR (date_gel IS NOT NULL AND effectif IS NOT NULL AND effectif >= 0 AND curseur IS NULL)))""",
        """CREATE TABLE pages_kerix(
            campagne TEXT NOT NULL REFERENCES pagination_kerix(campagne),
            curseur TEXT NOT NULL, suivante TEXT, fiches TEXT NOT NULL CHECK(json_valid(fiches)),
            PRIMARY KEY(campagne, curseur))""",
        """CREATE TABLE entreprises_kerix(
            campagne TEXT NOT NULL REFERENCES pagination_kerix(campagne),
            reference TEXT NOT NULL, nom TEXT NOT NULL, ville TEXT NOT NULL,
            activite TEXT NOT NULL, fiche TEXT NOT NULL, site TEXT,
            PRIMARY KEY(campagne, reference))""",
    ),
    (
        """CREATE TABLE soumissions_serp(
            lot TEXT PRIMARY KEY NOT NULL REFERENCES lots_kerix(id),
            entree TEXT NOT NULL CHECK(json_valid(entree)),
            debut TEXT NOT NULL, fin TEXT NOT NULL)""",
    ),
    (
        """CREATE TABLE evaluations_serp(
            id INTEGER PRIMARY KEY,
            campagne TEXT NOT NULL, lot TEXT NOT NULL REFERENCES soumissions_serp(lot),
            empreinte TEXT NOT NULL, entree TEXT NOT NULL CHECK(json_valid(entree)),
            preuves_brutes TEXT NOT NULL CHECK(json_valid(preuves_brutes)),
            modele TEXT NOT NULL, version_instructions TEXT NOT NULL, version_contrat TEXT NOT NULL,
            sortie TEXT CHECK(json_valid(sortie)), incident TEXT, detail TEXT,
            date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
        """CREATE UNIQUE INDEX decision_serp_acquise
            ON evaluations_serp(lot, empreinte) WHERE incident IS NULL""",
        """CREATE INDEX decisions_serp_par_campagne
            ON evaluations_serp(campagne, empreinte) WHERE incident IS NULL""",
    ),
    (
        """ALTER TABLE evaluations_serp ADD COLUMN reference INTEGER NOT NULL DEFAULT 0
            CHECK(reference IN (0, 1) AND (reference=0 OR (incident IS NULL AND sortie IS NOT NULL)))""",
        """UPDATE evaluations_serp SET reference=1 WHERE id IN (
            SELECT MIN(id) FROM evaluations_serp WHERE incident IS NULL AND sortie IS NOT NULL
            GROUP BY campagne, empreinte)""",
        "DROP INDEX decision_serp_acquise",
        "DROP INDEX decisions_serp_par_campagne",
        """CREATE UNIQUE INDEX decision_serp_de_reference
            ON evaluations_serp(campagne, empreinte) WHERE reference=1""",
    ),
    ("""CREATE TABLE incidents_serp_historiques(
        campagne TEXT NOT NULL, entreprise TEXT NOT NULL, cle_run TEXT NOT NULL REFERENCES runs(cle),
        PRIMARY KEY(campagne, entreprise))""",),
)


def initialiser(db):
    """Appliquer les versions manquantes en préservant la transaction de l'appelant."""
    if db.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS):
        return
    imbrique = db.in_transaction
    db.execute("SAVEPOINT migration_kerix" if imbrique else "BEGIN IMMEDIATE")
    try:
        # Une autre connexion a pu terminer la migration pendant l'attente.
        version, = db.execute("PRAGMA user_version").fetchone()
        if not 0 <= version <= len(MIGRATIONS):
            raise ValueError(f"Version du journal non prise en charge : {version}")
        for numero, instructions in enumerate(MIGRATIONS[version:], start=version + 1):
            for instruction in instructions:
                db.execute(instruction)
            db.execute(f"PRAGMA user_version = {numero}")
        db.execute("RELEASE migration_kerix" if imbrique else "COMMIT")
    except BaseException:
        if imbrique:
            db.execute("ROLLBACK TO migration_kerix")
            db.execute("RELEASE migration_kerix")
        elif db.in_transaction:
            db.execute("ROLLBACK")
        raise


@contextmanager
def transaction_immediate(db):
    """Valider sur disque avant de rendre la main au code qui démarre le run."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def est_campagne_kerix(db, campagne):
    """Reconnaître la configuration ou les traces d'un traitement Kerix."""
    return db.execute("""SELECT 1 FROM campagnes_kerix WHERE identifiant=?
        UNION ALL SELECT 1 FROM entrees_lots_kerix WHERE campagne=?
        UNION ALL SELECT 1 FROM entrees_verification_historique WHERE campagne=?
        AND resultat IS NOT NULL LIMIT 1""", (campagne, campagne, campagne)).fetchone() is not None


def version_profils_campagne(db, campagne, version=None):
    """Retrouver la collecte du fichier de campagne, y compris après réouverture."""
    if version is not None:
        db.execute("""INSERT INTO collecte_historique_kerix VALUES (?,?)
            ON CONFLICT(campagne) DO UPDATE SET version_profils=excluded.version_profils
            WHERE version_profils!=excluded.version_profils""", (campagne, version))
        return version
    collecte = db.execute("SELECT version_profils FROM collecte_historique_kerix WHERE campagne=?",
                          (campagne,)).fetchone()
    if collecte:
        return collecte[0]
    # Les journaux antérieurs peuvent ne connaître que la configuration identifiant + brief.
    ligne = db.execute("SELECT brief FROM campagnes_kerix WHERE identifiant=?", (campagne,)).fetchone()
    configuration = {"identifiant": campagne, "brief": json.loads(ligne[0]) if ligne else {}}
    return hashlib.sha256(json.dumps(configuration, sort_keys=True).encode()).hexdigest()


def profil_admission(db, version_campagne, identite, qualification, *, qualifier_archive=None):
    """Résoudre le profil dans la collecte de cette campagne selon les preuves conservées."""
    versions = db.execute("SELECT DISTINCT contenu FROM profils WHERE campagne=? AND url=?",
                          (version_campagne, identite)).fetchall()
    attendu = qualification.get("profil_sha256")
    if attendu is not None:
        for contenu, in versions:
            try:
                profil = json.loads(contenu)
            except (TypeError, ValueError):
                continue
            canonique = json.dumps(profil, ensure_ascii=False, sort_keys=True).encode()
            if isinstance(profil, dict) and hashlib.sha256(canonique).hexdigest() == attendu:
                return profil
    elif len(versions) == 1:
        from ..verification import qualifier_profil_kerix
        try:
            profil = json.loads(versions[0][0])
            preuve = (qualifier_archive or qualifier_profil_kerix)(profil)
        except (TypeError, ValueError, AttributeError):
            return None
        if preuve["verdict"] == "correspond" and all(
            preuve[k] == qualification.get(k) for k in ("email", "preuve_adresse", "preuve_employeur")
        ):
            return profil
    return None


def decisions_rattachees(db, campagne, version_profils, *, admises=False):
    """Relire les qualifications de campagne et leur rattachement démontré."""
    requete = """SELECT identite, qualification, verification, twenty_id FROM decisions
        WHERE campagne=? AND json_extract(qualification, '$.verdict')='correspond'"""
    if admises:
        requete += " AND json_extract(verification, '$.verdict')='accepte'"
    for identite, qualification, verification, crm in db.execute(requete, (campagne,)):
        q = json.loads(qualification)
        ref = q.get("entreprise")
        if not ref:
            profil = profil_admission(db, version_profils, identite, q)
            ref = profil.get("entreprise") if profil else None
        if isinstance(ref, str) and ref and isinstance(q.get("email"), str) and q["email"].strip():
            yield ref, q["email"], json.loads(verification) if verification else None, identite, crm


def boite_de_service(adresse):
    local = adresse.strip().casefold().partition("@")[0].partition("+")[0]
    return local in {"accueil", "admin", "assistance", "billing", "bonjour", "commercial",
                     "comptabilite", "contact", "direction", "hello", "hr", "info", "jobs",
                     "marketing", "no-reply", "noreply", "office", "postmaster", "reception",
                     "recrutement", "rh", "sales", "secretariat", "service", "support", "ventes"}


def _adresse_nominative(profil, adresse):
    """Dans une archive brute, confirmer le lien entre l'adresse et le nom de la personne."""
    def mots(texte):
        normalise = unicodedata.normalize("NFKD", texte.casefold())
        return re.findall(r"[^\W_]+", "".join(c for c in normalise if not unicodedata.combining(c)))

    nom = profil.get("nom") or profil.get("fullName")
    if not isinstance(nom, str):
        nom = " ".join(n for n in (profil.get("firstName"), profil.get("lastName")) if isinstance(n, str))
    identite = mots(nom)
    if not identite or boite_de_service(adresse):
        return False
    alias = "".join(mots(adresse.partition("@")[0].partition("+")[0]))
    prenom, famille = identite[0], identite[-1]
    variantes = {prenom, famille, "".join(identite), famille + prenom, prenom[0] + famille, prenom + famille[0],
                 famille + prenom[0], famille[0] + prenom}
    return alias in variantes


def candidats_archives(db, version_profils, *, nominatifs=False):
    """Adresses dont la qualification reste démontrable dans la collecte."""
    from ..verification import qualifier_profil_kerix
    for identite, contenu in db.execute("""SELECT url, contenu FROM profils WHERE campagne=?
            AND json_valid(contenu) AND json_type(contenu, '$.entreprise')='text'""", (version_profils,)):
        profil = json.loads(contenu)
        q = qualifier_profil_kerix(profil)
        if q["verdict"] == "correspond" and (not nominatifs or _adresse_nominative(profil, q["email"])):
            yield profil["entreprise"], q["email"], identite


class Rattachement:
    """Une réservation historique peut identifier l'entreprise seule."""
    def __init__(self):
        self.entreprises = set()
        self.identites = set()

    def ajouter(self, ref, identite=None):
        self.entreprises.add(ref)
        if identite is not None:
            self.identites.add(identite)

    @property
    def univoque(self):
        return len(self.entreprises) == 1 and len(self.identites) <= 1


def references_par_adresse(db, campagne, archives, decisions):
    """Réunir les entreprises et les identités attestées par adresse dans la campagne."""
    references = defaultdict(Rattachement)
    for ref, adresse, identite in db.execute("""SELECT entreprise, adresse, identite FROM entrees_lots_kerix
            WHERE campagne=? AND famille='verification' UNION ALL
            SELECT entreprise, adresse, identite FROM rattachements_kerix WHERE campagne=? UNION ALL
            SELECT entreprise, adresse, NULL FROM entrees_verification_historique
            WHERE campagne=? AND entreprise IS NOT NULL""", (campagne, campagne, campagne)):
        references[adresse].ajouter(ref, identite)
    for ref, adresse, _, identite, _ in decisions:
        references[adresse.strip().casefold()].ajouter(ref, identite)
    for ref, adresse, identite in archives:
        references[adresse].ajouter(ref, identite)
    return references
