"""Journal des sorties par révision et projection du détail autorisé."""

import json

from .journal import courant, encoder


def conserver(j, ref, role, sortie):
    with j.store.transaction() as db:
        courant(db, ref)
        db.execute(
            "CREATE TABLE IF NOT EXISTS pr_pieces(parcours,revision,role,sortie,PRIMARY KEY(parcours,revision,role))"
        )
        db.execute(
            "INSERT OR REPLACE INTO pr_pieces VALUES(?,?,?,?)",
            (ref.id, ref.revision, role, encoder(sortie)),
        )


def detail(db, id, revision):
    tables = {
        r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    if "pr_pieces" not in tables:
        return {}
    docs = {
        r[0]: json.loads(r[1])
        for r in db.execute(
            "SELECT role,sortie FROM pr_pieces WHERE parcours=? AND revision=?",
            (id, revision),
        )
    }
    if not docs:
        return {}
    # Le plan enregistré par la consolidation référence la révision de collecte
    # antérieure à la réservation d'une adresse corrigée.
    if "pr_corrections" in tables:
        plan = db.execute(
            "SELECT contenu FROM pr_corrections WHERE parcours=? AND revision=?",
            (id, revision),
        ).fetchone()
        if plan:
            origine = json.loads(plan[0])[0]["ref"]
            if origine["id"] == id and origine["revision"] < revision:
                for role, sortie in db.execute(
                    "SELECT role,sortie FROM pr_pieces WHERE parcours=? AND revision=? AND role IN ('recherche','persona')",
                    (id, origine["revision"]),
                ):
                    docs.setdefault(role, json.loads(sortie))
    p = {"sources": [], "limites": [], "corrections": docs.get("corrections", [])}
    for role in ("recherche", "persona"):
        sortie = docs.get(role, {})
        v = sortie.get("resultat") or {}
        if sortie.get("motif"):
            p["limites"].append(sortie["motif"])
        p["limites"].extend(v.get("limites_analyse", []))
        for s in v.get("sources", []):
            p["sources"].append(
                {
                    "id": role + "-" + s["id"],
                    "date": s.get("date") or s.get("consultation"),
                    "url": s.get("url") or s.get("reference"),
                    "extrait": s.get("extrait") or s.get("origine"),
                }
            )
    a = docs.get("angle", {}).get("resultat") or {}
    if a.get("issue") == "orientation":
        p["orientation"] = a
    elif a:
        dossier = a["dossier_justification"]
        p.update(
            evaluations=dossier["evaluations"],
            motif=dossier["tracabilite"]["motif_decision"],
        )
    if "pr_invitations" in tables:
        row = db.execute(
            "SELECT resultat FROM pr_invitations WHERE json_extract(signal,'$.parcours_id')=?",
            (id,),
        ).fetchone()
        if row:
            p["invitation"] = json.loads(row[0])
    return {"pieces": p}
