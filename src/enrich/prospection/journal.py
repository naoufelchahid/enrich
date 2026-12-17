"""Journal local. Toutes les mutations passent par Store.transaction (BEGIN IMMEDIATE)."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4


class Conflit(Exception):
    pass


def maintenant():
    return datetime.now(UTC).isoformat()


def encoder(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    )


@dataclass(frozen=True)
class Reference:
    id: str
    revision: int
    generation: int
    execution: str


SCHEMA = (
    "CREATE TABLE IF NOT EXISTS pr_clotures(parcours TEXT PRIMARY KEY,date TEXT NOT NULL,purge TEXT)",
    "CREATE TABLE IF NOT EXISTS pr_creneaux(tentative TEXT PRIMARY KEY,fuseau TEXT,version INTEGER)",
    "CREATE TABLE IF NOT EXISTS pr_plans(espace TEXT PRIMARY KEY,contenu TEXT)",
    """CREATE TABLE IF NOT EXISTS pr_selections(
       espace TEXT,personne TEXT,generation INTEGER,statut TEXT,date TEXT,auteur TEXT,
       version INTEGER,retrait TEXT,parcours TEXT,operation TEXT,
       PRIMARY KEY(espace,personne,generation), UNIQUE(parcours))""",
    "CREATE INDEX IF NOT EXISTS pr_file ON pr_selections(espace,statut,date,personne)",
    """CREATE TABLE IF NOT EXISTS pr_tentatives(
    id TEXT PRIMARY KEY,parcours TEXT, revision INTEGER,validation TEXT,cible TEXT,
    jour TEXT,instant TEXT,fin TEXT,place INTEGER DEFAULT 1, engagement INTEGER DEFAULT 0,
    correlation TEXT UNIQUE, cloture INTEGER DEFAULT 0,controles TEXT,resultat TEXT,
    identification TEXT,verification TEXT,rang INTEGER,echeance TEXT,reservation TEXT,
    CHECK(engagement=0 OR place=1 OR cloture=1))""",
    "CREATE UNIQUE INDEX IF NOT EXISTS pr_place ON pr_tentatives(parcours) WHERE place=1",
    "CREATE UNIQUE INDEX IF NOT EXISTS pr_adresse ON pr_tentatives(cible) WHERE engagement=1 AND cloture=0",
    "CREATE TABLE IF NOT EXISTS pr_oppositions(type,cle,date,PRIMARY KEY(type,cle))",
    "CREATE TABLE IF NOT EXISTS pr_verifications(parcours,revision,cle,date,resultat,preuve)",
    "CREATE TABLE IF NOT EXISTS pr_cibles(cle PRIMARY KEY,parcours,revision,etat,controle)",
    """CREATE TABLE IF NOT EXISTS pr_messages(
 parcours TEXT,revision INTEGER,version INTEGER,entree TEXT,signature TEXT,prompt TEXT,
 writer TEXT,message TEXT,revue TEXT,observations TEXT,verdict TEXT,motif TEXT,validation_id TEXT UNIQUE,
 PRIMARY KEY(parcours,revision,version))""",
    """
CREATE TABLE IF NOT EXISTS pr_parcours(
 id TEXT PRIMARY KEY,workspace TEXT NOT NULL,personne TEXT NOT NULL,selection TEXT NOT NULL,
 entreprise TEXT NOT NULL,generation INTEGER NOT NULL CHECK(generation>0),
 execution TEXT NOT NULL,revision INTEGER DEFAULT 1 CHECK(revision>0),
 actif INTEGER DEFAULT 1,retire INTEGER DEFAULT 0,mode TEXT DEFAULT 'commercial',cible TEXT,
 etape TEXT DEFAULT 'reserve',motif TEXT,echeance TEXT,ressources TEXT NOT NULL,
 report TEXT,technique INTEGER DEFAULT 0,redaction INTEGER DEFAULT 0,validation TEXT,
 transmission TEXT DEFAULT 'aucune', UNIQUE(workspace,personne,generation))""",
    "CREATE UNIQUE INDEX IF NOT EXISTS pr_unique ON pr_parcours(actif) WHERE actif=1",
    """CREATE TABLE IF NOT EXISTS pr_etapes(
 cle TEXT PRIMARY KEY,parcours TEXT,revision INTEGER,execution TEXT,noeud TEXT,operation TEXT,
 entree TEXT,version INTEGER,etat TEXT DEFAULT 'prete',run TEXT,resultat TEXT,erreurs TEXT,
 duree REAL,curseur TEXT, UNIQUE(parcours,revision,noeud,operation))""",
    """CREATE TABLE IF NOT EXISTS pr_evenements(
 operation TEXT PRIMARY KEY,parcours TEXT,revision INTEGER,personne TEXT,date TEXT,
 motif TEXT,etape TEXT,tentative TEXT)""",
    """CREATE TABLE IF NOT EXISTS pr_reports(
 operation TEXT PRIMARY KEY,version INTEGER,accuse TEXT,incident TEXT)""",
    """CREATE TABLE IF NOT EXISTS pr_format(
 cle TEXT,rang INTEGER,demande TEXT,PRIMARY KEY(cle,rang))""",
    """CREATE TABLE IF NOT EXISTS pr_commandes(
 espace TEXT,operation TEXT,contenu TEXT,reponse TEXT,PRIMARY KEY(espace,operation))""",
    """CREATE TABLE IF NOT EXISTS pr_profils(
 version TEXT PRIMARY KEY,ressources TEXT,actif INTEGER,retire INTEGER DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS pr_revisions(
 parcours TEXT,revision INTEGER,ressources TEXT,PRIMARY KEY(parcours,revision))""",
)


def courant(db, ref):
    row = db.execute(
        """SELECT * FROM pr_parcours WHERE id=? AND revision=? AND generation=?
    AND execution=? AND actif=1 AND retire=0""",
        (ref.id, ref.revision, ref.generation, ref.execution),
    ).fetchone()
    if not row:
        raise Conflit("Exécution périmée")
    return row


class Journal:
    def __init__(self, store):
        self.store = store
        with store.transaction() as db:
            for sql in SCHEMA:
                db.execute(sql)

    def reserver(self, id, espace, personne, selection, entreprise, generation):
        with self.store.transaction() as db:
            if opposition(db, personne, None):
                raise Conflit("Désinscription")
            return reserver_dans(
                db, id, espace, personne, selection, entreprise, generation
            )

    def active(self):
        with self.store.transaction() as db:
            row = db.execute(
                "SELECT id,revision,generation,execution FROM pr_parcours WHERE actif=1"
            ).fetchone()
            return Reference(*row) if row else None

    def liberer(self, ref):
        with self.store.transaction() as db:
            row = db.execute(
                "SELECT * FROM pr_parcours WHERE id=? AND revision=? AND generation=? AND execution=? AND actif=1",
                (ref.id, ref.revision, ref.generation, ref.execution),
            ).fetchone()
            if (
                not row
                or row["transmission"] in ("engagee", "incertain")
                or (
                    row["report"] != "reussie"
                    or not db.execute(
                        """SELECT 1 FROM pr_evenements JOIN pr_reports USING(operation)
                    WHERE parcours=? AND revision=? AND accuse IS NOT NULL AND etape=?""",
                        (ref.id, ref.revision, row["etape"]),
                    ).fetchone()
                )
            ):
                raise Conflit("Report non confirmé")
            from .reports import suivi

            statut = suivi(db, row)["statut"]
            db.execute(
                "UPDATE pr_selections SET statut=? WHERE parcours=? AND (retrait IS NULL OR ? IN ('accepte','refuse'))",
                (statut, ref.id, row["transmission"]),
            )
            db.execute("UPDATE pr_parcours SET actif=0 WHERE id=?", (ref.id,))
            db.execute(
                "INSERT INTO pr_clotures(parcours,date) VALUES(?,?)",
                (ref.id, maintenant()),
            )


def opposition(db, personne, cible):
    return bool(
        db.execute(
            "SELECT 1 FROM pr_oppositions WHERE (type='personne' AND cle=?) OR (type='cible' AND cle=?)",
            (personne, cible),
        ).fetchone()
    )


def annuler(db, p, retrait_selection):
    from .reports import evenement

    engage = p["transmission"] not in ("aucune", "close_sans_appel")
    motif = (
        "Tentative déjà engagée"
        if engage
        else "Sélection retirée"
        if retrait_selection
        else "Désinscription"
    )
    if not engage:
        db.execute(
            "UPDATE pr_tentatives SET place=0 WHERE parcours=? AND engagement=0",
            (p["id"],),
        )
        db.execute("DELETE FROM pr_cibles WHERE parcours=?", (p["id"],))
        db.execute(
            "UPDATE pr_parcours SET validation=NULL,echeance=NULL WHERE id=?",
            (p["id"],),
        )
    if retrait_selection:
        db.execute(
            "UPDATE pr_selections SET retrait=?,statut='Non sélectionné' WHERE parcours=? AND retrait IS NULL",
            (maintenant(), p["id"]),
        )
        db.execute("UPDATE pr_parcours SET retire=1 WHERE id=?", (p["id"],))
    evenement(
        db,
        p,
        p["etape"] if engage else "retire" if retrait_selection else "bloque",
        motif,
    )
    return motif


def retrait(j, ref, operation):
    with j.store.transaction() as db:
        p = db.execute(
            "SELECT * FROM pr_parcours WHERE id=? AND generation=?",
            (ref.id, ref.generation),
        ).fetchone()
        if not p:
            raise Conflit()
        args = p["workspace"], operation
        contenu = encoder(["retrait", ref.id, ref.generation])
        old = db.execute(
            "SELECT * FROM pr_commandes WHERE espace=? AND operation=?", args
        ).fetchone()
        if old:
            if old["contenu"] != contenu:
                raise Conflit()
            return json.loads(old["reponse"])
        if not p["actif"] or p["retire"]:
            raise Conflit()
        motif = annuler(db, p, True)
        db.execute(
            "INSERT INTO pr_commandes VALUES(?,?,?,?)", (*args, contenu, encoder(motif))
        )
        return motif


def desinscrire(j, *, personne=None, cible=None):
    if bool(personne) == bool(cible):
        raise ValueError()
    if cible:
        cible = cible.strip().casefold()
    with j.store.transaction() as db:
        if db.execute(
            "INSERT OR IGNORE INTO pr_oppositions VALUES(?,?,?)",
            ("personne" if personne else "cible", personne or cible, maintenant()),
        ).rowcount:
            for p in db.execute(
                "SELECT * FROM pr_parcours WHERE actif=1 AND (personne=? OR cible=?)",
                (personne, cible),
            ).fetchall():
                annuler(db, p, False)


def reserver_dans(db, id, espace, personne, selection, entreprise, generation):
    if (
        not all((id, espace, personne, selection, entreprise))
        or type(generation) != int
        or generation < 1
    ):
        raise ValueError("Réservation invalide")
    ref = Reference(id, 1, generation, uuid4().hex)
    if db.execute(
        """SELECT 1 FROM pr_parcours WHERE actif=1 OR report='en_attente'
    OR (workspace=? AND personne=? AND generation>=?)""",
        (espace, personne, generation),
    ).fetchone():
        raise Conflit("Verrou, report ou génération")
    profil = db.execute(
        "SELECT ressources FROM pr_profils WHERE actif=1 AND retire=0"
    ).fetchone()
    ressources = profil[0] if profil else "{}"
    db.execute(
        """INSERT INTO pr_parcours(id,workspace,personne,selection,entreprise,generation,execution,ressources)
    VALUES(?,?,?,?,?,?,?,?)""",
        (
            id,
            espace,
            personne,
            selection,
            entreprise,
            generation,
            ref.execution,
            ressources,
        ),
    )
    db.execute("INSERT INTO pr_revisions VALUES(?,1,?)", (id, ressources))
    return ref
