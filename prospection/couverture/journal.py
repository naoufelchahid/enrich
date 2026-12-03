"""Migrations additives du journal. Chaque entrée de MIGRATIONS ajoute une version."""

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
