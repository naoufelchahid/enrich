"""Trace minimale des outils MCP Enrich, sans arguments ni contenu des réponses."""

import json
import logging

from .capacites import OUTILS


def outils_brouillons(role):
    if role == "recherche":
        return OUTILS[role] | {"get_research_budget"}
    return OUTILS["persona" if role == "identification" else role]


def noter(dossier, role, evenement):
    try:
        with (dossier / f"mcp-{role}.log").open("a") as f:
            f.write(evenement + "\n")
    except OSError:
        logging.getLogger(__name__).warning("Trace MCP indisponible pour %s", role)


def publier(dossier, parcours, fiche):
    from .linkedin_brouillons import LinkedIn

    profil = LinkedIn(dossier, fiche).profil
    linkedin = ["get_person_profile"] if profil else ["search_people"]
    if not profil and not (fiche.get("nom") and fiche.get("societe")):
        linkedin = []
    alternatives = {
        "recherche": ["search", "fetch_content"],
        "identification": linkedin,
        "persona": linkedin,
        "angle": ["classer_angles"],
    }
    trace = {}
    for role, choix in alternatives.items():
        fichier = dossier / f"mcp-{role}.log"
        if not fichier.exists():
            continue
        lignes = fichier.read_text().splitlines()
        permis = outils_brouillons(role)
        trace[role] = {
            "termine": "sortie" in lignes,
            "appels": [n for n in lignes if n in permis],
            "alternatives": choix,
        }
    if trace:
        base = dossier.parent / "tool-correctness"
        file = base / "attente"
        file.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Publication atomique hors du dossier temporaire du graphe.
        tmp = dossier / "outils.json"
        tmp.write_text(json.dumps(trace))
        tmp.replace(file / f"{parcours}.json")
