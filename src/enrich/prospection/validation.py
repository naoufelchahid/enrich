"""Seul le journal résout la référence opaque avant engagement."""

import json
from secrets import token_urlsafe

from .journal import Conflit, courant
from .message import assembler, empreinte
from .redaction import ReviewerResult, WriterInput, WriterResult


def disponible(db, ref):
    p = courant(db, ref)
    if (
        p["transmission"] not in ("aucune", "close_sans_appel")
        or not p["cible"]
        or not db.execute(
            """SELECT 1 FROM pr_cibles WHERE parcours=? AND revision=? AND cle=? AND etat=?
        AND (etat='orientation_standard' OR controle IS NOT NULL)""",
            (ref.id, ref.revision, p["cible"], p["mode"]),
        ).fetchone()
        or not db.execute(
            "SELECT 1 FROM pr_profils WHERE ressources=? AND retire=0",
            (p["ressources"],),
        ).fetchone()
    ):
        raise Conflit("Cible ou profil indisponible")
    return p


def figer(db, ref):
    disponible(db, ref)
    token = token_urlsafe()
    db.execute(
        "UPDATE pr_parcours SET validation=?,etape='valide',motif=NULL WHERE id=?",
        (token, ref.id),
    )
    return token


def resoudre_validation(db, ref, token):
    p = disponible(db, ref)
    if not token or p["validation"] != token or p["etape"] != "valide":
        raise Conflit("Validation absente")
    row = db.execute(
        "SELECT * FROM pr_messages WHERE parcours=? AND revision=? AND version=? AND validation_id=? AND verdict='accepted'",
        (ref.id, ref.revision, p["redaction"] + 1, token),
    ).fetchone()
    if not row:
        raise Conflit("Validation périmée")
    m = json.loads(row["message"])
    r = ReviewerResult.model_validate_json(row["revue"]).model_dump()
    original, defauts = assembler(
        WriterInput.model_validate_json(row["entree"]),
        WriterResult.model_validate_json(row["writer"]),
        ref.id,
        ref.revision,
        p["cible"],
        row["signature"],
        row["prompt"],
    )
    if defauts or original != m:
        raise Conflit("Dépendances de validation modifiées")
    if (
        empreinte(m),
        m["cible"],
        m["mode"],
        m["profil"],
        m["version"],
        m["revision"],
        m["parcours"],
        r["verdict"],
    ) != (
        r["empreinte"],
        p["cible"],
        p["mode"],
        json.loads(p["ressources"])["version"],
        row["version"],
        ref.revision,
        ref.id,
        "accepted",
    ) or m["empreinte"] != r["empreinte"]:
        raise Conflit("Contenu modifié")
    return m


def verifier(j, ref, token):
    with j.store.transaction() as db:
        return resoudre_validation(db, ref, token)
