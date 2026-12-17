"""Une ligne par version, y compris les refus formels. Aucun appel réseau sous verrou."""

import json
from uuid import uuid4

from .journal import Conflit, encoder
from .message import assembler, empreinte, relecture
from .redaction import ReviewerResult, WriterInput, WriterResult
from .reports import inscrire
from .sortie import controler
from .validation import disponible, figer


def enregistrer(db, ref, ctx, signature, prompt):
    db.execute(
        "INSERT INTO pr_messages(parcours,revision,version,entree,signature,prompt) VALUES(?,?,?,?,?,?)",
        (
            ref.id,
            ref.revision,
            ctx.version,
            encoder(ctx.model_dump()),
            signature,
            prompt,
        ),
    )
    db.execute("UPDATE pr_parcours SET etape='writer' WHERE id=?", (ref.id,))
    return {"etat": "writer", "entree": ctx.model_dump(exclude_none=False)}


def ouvrir(j, ref, ctx, signature, prompt):
    with j.store.transaction() as db:
        p = disponible(db, ref)
        if (
            ctx.version != 1
            or p["etape"] != ctx.mode
            or p["mode"] != ctx.mode
            or json.loads(p["ressources"])["version"] != ctx.version_profil_commercial
            or not signature.strip()
            or not prompt.strip()
        ):
            raise Conflit("Décision périmée")
        return enregistrer(db, ref, ctx, signature, prompt)


def arret(db, ref, motif, etat="examen"):
    inscrire(db, ref, uuid4().hex, etat, motif, ref.revision)
    return {"etat": etat, "motif": motif}


def attendu(db, ref, role, v):
    p = disponible(db, ref)
    row = db.execute(
        "SELECT * FROM pr_messages WHERE parcours=? AND revision=? AND version=?",
        (ref.id, ref.revision, v),
    ).fetchone()
    if (
        not row
        or p["etape"] != role
        or row["verdict"]
        or role not in ("writer", "reviewer")
    ):
        raise Conflit("Résultat périmé")
    return p, row


def traiter(j, ref, role, v, raw, rang=0):
    with j.store.transaction() as db:
        attendu(db, ref, role, v)
    modele = WriterResult if role == "writer" else ReviewerResult
    rep = controler(j, ref, role, "redaction", modele, raw, rang, version=v)
    if (
        "numero_correction_format" in rep
        or rep.get("etat") in ("panne", "attente", "rapprocher")
        or "erreurs" in rep
    ):
        return rep
    with j.store.transaction() as db:
        p, row = attendu(db, ref, role, v)
        if rep["etat"] != "ok":
            return arret(db, ref, rep["motif"])
        ctx = WriterInput.model_validate_json(row["entree"])
        r = modele.model_validate(rep["resultat"])
        cle = (ref.id, ref.revision, v)
        if role == "writer":
            try:
                m, obs = assembler(
                    ctx,
                    r,
                    ref.id,
                    ref.revision,
                    p["cible"],
                    row["signature"],
                    row["prompt"],
                )
            except Conflit as e:
                return arret(db, ref, str(e))
            db.execute(
                "UPDATE pr_messages SET writer=?,message=? WHERE parcours=? AND revision=? AND version=?",
                (encoder(rep["resultat"]), encoder(m), *cle),
            )
            db.execute(
                "UPDATE pr_parcours SET redaction=?,etape='reviewer' WHERE id=?",
                (v - 1, ref.id),
            )
            if not obs:
                return {"etat": "reviewer", "entree": relecture(ctx, m).model_dump()}
            verdict, motif, revue = "rejected", "Défaut formel", None
        else:
            m = json.loads(row["message"])
            b = ctx.brief_commercial
            if (
                empreinte(m) != m["empreinte"]
                or (
                    r.empreinte,
                    r.version,
                    r.mode,
                    r.destinataire_id,
                    r.angle_controle,
                    r.niveau_personnalisation,
                    r.version_prompt,
                    r.version_profil_commercial,
                    p["cible"],
                )
                != (
                    m["empreinte"],
                    v,
                    ctx.mode,
                    ctx.destinataire_id,
                    b and b.angle_retenu,
                    b and b.niveau_personnalisation,
                    row["prompt"],
                    ctx.version_profil_commercial,
                    m["cible"],
                )
                or not set(r.preuves) <= {s.id for s in ctx.sources}
            ):
                return arret(db, ref, "Revue incohérente")
            obs = [
                json.loads(x)
                for x in dict.fromkeys(encoder(c.model_dump()) for c in r.corrections)
            ]
            verdict, motif, revue = (
                r.verdict,
                r.motif_examen_humain or r.motif,
                encoder(rep["resultat"]),
            )
        token = figer(db, ref) if verdict == "accepted" else None
        db.execute(
            "UPDATE pr_messages SET revue=?,observations=?,verdict=?,motif=?,validation_id=? WHERE parcours=? AND revision=? AND version=?",
            (revue, encoder(obs), verdict, motif, token, *cle),
        )
        if token:
            return {"etat": "valide", "validation_id": token}
        if verdict == "examen":
            return arret(db, ref, motif)
        if v == 3:
            return arret(db, ref, "Erreur de rédaction", "erreur_redaction")
        precedent = {
            "version": v,
            "destinataire_id": ctx.destinataire_id,
            "objet": m["objet"],
            "corps": json.loads(
                db.execute(
                    "SELECT writer FROM pr_messages WHERE parcours=? AND revision=? AND version=?",
                    cle,
                ).fetchone()[0]
            )["email"]["corps"],
            "angle_retenu": ctx.brief_commercial and ctx.brief_commercial.angle_retenu,
        }
        suivant = WriterInput.model_validate(
            dict(
                ctx.model_dump(),
                version=v + 1,
                texte_precedent=precedent,
                observations=obs,
            )
        )
        return enregistrer(db, ref, suivant, row["signature"], row["prompt"])


def versions(db, id):
    return [
        dict(
            revision=r["revision"],
            version=r["version"],
            verdict=r["verdict"],
            motif=r["motif"],
            observations=json.loads(r["observations"] or "[]"),
            **{k: m[k] for k in ("objet", "corps", "cible", "controles")},
        )
        for r in db.execute(
            "SELECT * FROM pr_messages WHERE parcours=? AND message IS NOT NULL ORDER BY revision,version",
            (id,),
        )
        for m in [json.loads(r["message"])]
    ]


def historique(j, id):
    with j.store.transaction() as db:
        return versions(db, id)


def reprendre(j, ref, role):
    with j.store.transaction() as db:
        p = disponible(db, ref)
        row = db.execute(
            "SELECT * FROM pr_messages WHERE parcours=? AND revision=? ORDER BY version DESC LIMIT 1",
            (ref.id, ref.revision),
        ).fetchone()
        if not row or p["etape"] != role or row["verdict"]:
            raise Conflit("Aucune réponse attendue")
        ctx = WriterInput.model_validate_json(row["entree"])
        if role == "reviewer":
            ctx = relecture(ctx, json.loads(row["message"]))
        key = encoder([ref.id, ref.revision, role, "redaction", row["version"]])
        correction = db.execute(
            "SELECT demande FROM pr_format WHERE cle=? ORDER BY rang DESC LIMIT 1",
            (key,),
        ).fetchone()
        return ctx, json.loads(correction[0]) if correction else None
