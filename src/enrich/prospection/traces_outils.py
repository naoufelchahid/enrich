"""Trace minimale des outils MCP Enrich, sans arguments ni contenu des réponses."""

import json
import logging
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .capacites import OUTILS


def outils_brouillons(role):
    if role == "angle":
        return set()
    return OUTILS["persona" if role == "identification" else role]


def noter(dossier, role, evenement):
    try:
        with (dossier / f"mcp-{role}.log").open("a") as f:
            f.write(evenement + "\n")
    except OSError:
        logging.getLogger(__name__).warning("Trace MCP indisponible pour %s", role)


def lecture_native(dossier, parcours):
    """DeepEval ne reçoit que les événements MCP du worker de ce parcours."""
    trace = {
        "termine": False,
        "appels": [],
        "alternatives": ["search", "fetch_content"],
    }
    home = os.environ.get("CODEX_HOME")
    if not home:
        return trace
    # La durée maximale du graphe est de 30 min. Couvrir le passage à minuit.
    jour = datetime.now(UTC).date()
    for date in (jour, jour - timedelta(days=1), jour + timedelta(days=1)):
        sessions = Path(home) / "sessions" / date.strftime("%Y/%m/%d")
        for path in sessions.glob("rollout-*.jsonl"):
            try:
                with path.open() as f:
                    meta = json.loads(f.readline())
                    if meta.get("type") != "session_meta" or meta["payload"].get(
                        "cwd"
                    ) != str(dossier.resolve()):
                        continue
                    actif = False
                    for ligne in f:
                        event = json.loads(ligne)
                        p = event["payload"]
                        if (
                            p.get("role") == "user"
                            and "ROLE_recherche" in ligne
                            and parcours in ligne
                        ):
                            actif = True
                        if not actif or event.get("type") != "event_msg":
                            continue
                        if p.get("type") == "task_complete":
                            trace["termine"] = True
                            break
                        item = p.get("item") or {}
                        if (
                            p.get("type") == "item_completed"
                            and item.get("type") == "McpToolCall"
                            and item.get("server") == "tinyfish"
                            and item.get("status") == "completed"
                            and item.get("tool")
                            in {
                                "get_wallet",
                                "get_search_usage",
                                "list_fetch_usage",
                                "search",
                                "fetch_content",
                            }
                            and isinstance(item.get("result"), dict)
                            and not item["result"].get("isError")
                            and not item["result"].get("is_error")
                        ):
                            trace["appels"].append(item["tool"])
                    if actif:
                        return trace
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue
    return trace


def publier(dossier, parcours, fiche):
    from .linkedin_brouillons import LinkedIn

    profil = LinkedIn(dossier, fiche).profil
    linkedin = ["get_person_profile"] if profil else ["search_people"]
    if not profil and not (fiche.get("nom") and fiche.get("societe")):
        linkedin = []
    alternatives = {
        "identification": linkedin,
        "persona": linkedin,
    }
    trace = {"recherche": lecture_native(dossier, parcours)}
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
