import hashlib
import json
from uuid import uuid4

from .journal import Conflit, courant, encoder, maintenant


def preparer(j, ref, noeud, operation, entree, version=None):
    contenu = encoder(entree)
    with j.store.transaction() as db:
        courant(db, ref)
        args = (ref.id, ref.revision, noeud, operation)
        old = db.execute(
            "SELECT * FROM pr_etapes WHERE parcours=? AND revision=? AND noeud=? AND operation=?",
            args,
        ).fetchone()
        if old:
            if (old["execution"], old["entree"], old["version"]) != (
                ref.execution,
                contenu,
                version,
            ):
                raise Conflit()
            return old["cle"]
        key = uuid4().hex
        db.execute(
            "INSERT INTO pr_etapes(cle,parcours,revision,noeud,operation,execution,entree,version) VALUES(?,?,?,?,?,?,?,?)",
            (key, *args, ref.execution, contenu, version),
        )
        return key


def obtenir(db, ref, key):
    courant(db, ref)
    row = db.execute(
        "SELECT * FROM pr_etapes WHERE cle=? AND parcours=? AND revision=? AND execution=?",
        (key, ref.id, ref.revision, ref.execution),
    ).fetchone()
    if not row:
        raise Conflit()
    return row


def lier(j, ref, key, run):
    with j.store.transaction() as db:
        row = obtenir(db, ref, key)
        if not run or row["run"] not in (None, run) or row["resultat"]:
            raise Conflit()
        db.execute("UPDATE pr_etapes SET run=?,etat='lancee' WHERE cle=?", (run, key))


def terminer(j, ref, key, run, data, duree, references=(), erreurs=(), curseur=None):
    with j.store.transaction() as db:
        row = obtenir(db, ref, key)
        if not run or row["run"] != run or row["resultat"]:
            raise Conflit()
        result = {
            "parcours": ref.id,
            "revision": ref.revision,
            "producteur": row["noeud"],
            "date": maintenant(),
            "empreinte": hashlib.sha256(encoder(data).encode()).hexdigest(),
            "references": references,
            "donnees": data,
        }
        db.execute(
            """UPDATE pr_etapes SET etat='terminee',resultat=?,erreurs=?,duree=?,curseur=? WHERE cle=?""",
            (encoder(result), encoder(erreurs), duree, encoder(curseur), key),
        )
        if row["noeud"] not in ("individuel", "pilotage"):
            db.execute(
                "UPDATE pr_parcours SET etape=? WHERE id=?", (row["noeud"], ref.id)
            )


def lire(j, ref, key):
    with j.store.transaction() as db:
        return json.loads(obtenir(db, ref, key)["resultat"] or "null")


def retour(j, ref, key, run, data):
    with j.store.transaction() as db:
        row = courant(db, ref)
        attendu = {
            "parcours_id": ref.id,
            "revision": ref.revision,
            "personne_id": row["personne"],
            "selection_id": row["selection"],
            "cle": key,
        }
        if any(encoder(data.get(k)) != encoder(v) for k, v in attendu.items()):
            raise Conflit()
    terminer(j, ref, key, run, data, data["duree"], data["references"])
