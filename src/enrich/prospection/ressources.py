"""Versions immuables extraites des objets Git sans lire le dossier de travail."""

import json
import subprocess
from hashlib import sha256
from uuid import uuid4

from .journal import Conflit, encoder


def figer(repo, revision, version, chemins):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])

    commit = (
        git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}")
        .decode()
        .strip()
    )
    if (
        not version
        or not {"profil", "commun", "prompt", "skill", "regles"} <= chemins.keys()
    ):
        raise ValueError("Ressources manquantes")
    pieces = {}
    for nom, path in chemins.items():
        blob = git("cat-file", "blob", f"{commit}:{path}")
        pieces[nom] = {
            "chemin": path,
            "commit": commit,
            "empreinte": sha256(blob).hexdigest(),
        }
    return {"version": version, "pieces": pieces}


def activer(j, manifest):
    with j.store.transaction() as db:
        version = manifest["version"]
        contenu = encoder(manifest)
        old = db.execute(
            "SELECT * FROM pr_profils WHERE version=?", (version,)
        ).fetchone()
        if old and (old["retire"] or old["ressources"] != contenu):
            raise Conflit()
        db.execute("UPDATE pr_profils SET actif=0")
        db.execute(
            """INSERT INTO pr_profils(version,ressources,actif) VALUES(?,?,1)
        ON CONFLICT(version) DO UPDATE SET actif=1""",
            (version, contenu),
        )


def retirer(j, version):
    with j.store.transaction() as db:
        db.execute(
            """UPDATE pr_tentatives SET place=0 WHERE engagement=0 AND parcours IN (SELECT id FROM pr_parcours WHERE actif=1 AND json_extract(ressources,'$.version')=?)""",
            (version,),
        )
        db.execute("UPDATE pr_profils SET actif=0,retire=1 WHERE version=?", (version,))
        db.execute(
            """UPDATE pr_parcours SET validation=NULL,etape='examen',motif='Profil retiré'
        WHERE actif=1 AND json_extract(ressources,'$.version')=? AND transmission IN ('aucune','close_sans_appel')""",
            (version,),
        )


def resoudre(j, id, revision, operation, version):
    with j.store.transaction() as db:
        row = db.execute("SELECT * FROM pr_parcours WHERE id=?", (id,)).fetchone()
        if not row:
            raise Conflit()
        contenu = encoder(["profil", id, revision, version])
        args = (row["workspace"], operation)
        old = db.execute(
            "SELECT * FROM pr_commandes WHERE espace=? AND operation=?", args
        ).fetchone()
        if old:
            if old["contenu"] != contenu:
                raise Conflit()
            return json.loads(old["reponse"])
        remplacer(db, row, revision, version)
        db.execute(
            "INSERT INTO pr_commandes VALUES(?,?,?,?)",
            (*args, contenu, encoder(revision + 1)),
        )
        return revision + 1


def remplacer(db, row, revision, version):
    from .journal import opposition

    id = row["id"]
    if opposition(db, row["personne"], row["cible"]):
        raise Conflit("Désinscription")
    if (
        not row["actif"]
        or row["retire"]
        or row["revision"] != revision
        or row["transmission"] not in ("aucune", "close_sans_appel")
    ):
        raise Conflit()
    profil = json.loads(row["ressources"]).get("version")
    if not db.execute(
        "SELECT 1 FROM pr_profils WHERE version=? AND retire=1", (profil,)
    ).fetchone():
        raise Conflit()
    new = db.execute(
        "SELECT ressources FROM pr_profils WHERE version=? AND retire=0", (version,)
    ).fetchone()
    if not new:
        raise Conflit()
    db.execute(
        """UPDATE pr_parcours SET revision=revision+1,execution=?,ressources=?,redaction=0,
    cible=NULL,validation=NULL,etape='controler_cible',motif=NULL WHERE id=?""",
        (uuid4().hex, new[0], id),
    )
    db.execute("DELETE FROM pr_cibles WHERE parcours=? AND revision=?", (id, revision))
    db.execute("INSERT INTO pr_revisions VALUES(?,?,?)", (id, revision + 1, new[0]))
