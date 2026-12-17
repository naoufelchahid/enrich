"""Adaptation de skills/enrich-angle/scripts/score.py avec trace FR-012."""

import hashlib

from .journal import encoder

ANGLES = ("capacite", "ventes", "charges", "valeur")


def classer_angles(candidats, *, parcours_id):
    if (
        not isinstance(candidats, list)
        or not isinstance(parcours_id, str)
        or not parcours_id.strip()
    ):
        raise ValueError("Calcul sans référence")
    retenus = []
    exclus = []
    for c in candidats:
        if (
            not isinstance(c, dict)
            or c.get("angle") not in ANGLES
            or not isinstance(c.get("tache"), str)
            or not c["tache"].strip()
        ):
            raise ValueError("Candidat")
        notes = [c.get(k) for k in ("appui", "lien")]
        if any(type(n) != int or n not in range(3) for n in notes):
            raise ValueError("Axe")
        h = c.get("hypotheses")
        if (
            not isinstance(h, list)
            or any(not isinstance(x, str) or not x.strip() for x in h)
            or len({x.strip().casefold() for x in h}) != len(h)
        ):
            raise ValueError("Hypothèses")
        poste, besoin = c.get("pertinence_poste"), c.get("besoin_ia")
        if poste not in (
            None,
            "pertinente",
            "inconnue",
            "incompatible",
        ) or besoin not in (
            None,
            "documente",
            "inconnu",
            "deja_couvert",
            "incompatible",
        ):
            raise ValueError("Éligibilité")
        motif = (
            "poste incompatible"
            if poste == "incompatible"
            else besoin
            if besoin in ("deja_couvert", "incompatible")
            else "axe nul"
            if not min(notes)
            else None
        )
        ligne = {**c, "score": sum(notes)}
        if motif:
            exclus.append({**ligne, "motif": motif})
        else:
            retenus.append(ligne)
    top = [c for c in retenus if c["score"] == max(x["score"] for x in retenus)]
    fin = [
        c for c in top if len(c["hypotheses"]) == min(len(x["hypotheses"]) for x in top)
    ]
    angles = sorted({c["angle"] for c in fin})
    empreintes = {
        a: hashlib.sha256(f"{parcours_id}:{a}".encode()).hexdigest() for a in angles
    }
    angle = min(angles, key=empreintes.get, default=None)
    return {
        "candidats": retenus,
        "exclusions": exclus,
        "finalistes": angles,
        "empreintes": empreintes,
        "gagnant": min(
            (c for c in fin if c["angle"] == angle), key=encoder, default=None
        ),
        "methode": "empreinte"
        if len(angles) > 1
        else "hypotheses_indispensables"
        if len({c["angle"] for c in top}) > 1
        else "score_total"
        if angles
        else None,
    }
