"""Serveur MCP local dédié à une seule fiche et un seul rôle de brouillon."""

import json
import sys
from pathlib import Path

from .capacites import OUTILS
from .journal import encoder

MISSIONS = {
    "recherche": """Appelle obligatoirement search (étape site, recrutement ou presse) et fetch_content pour les pages disponibles via le régulateur local. Choisis une étape du programme marocain, sans transmettre de données personnelles. Lis les pages utiles. N'invente aucune donnée si le quota est inconnu. En cas d'attente ou de panne, retourne cet état au graphe.""",
}


class CollecteInterrompue(RuntimeError):
    """Message public sans données techniques ni personnelles."""


def verifier_collecte(travail, role):
    if role == "recherche":
        path = travail / "web.json"
        if not path.exists():
            raise CollecteInterrompue(
                "Recherche interrompue. Aucun appel TinyFish observé."
            )
        trace = json.loads(path.read_text())
        if trace["etat"] == "attente":
            raise CollecteInterrompue(
                "Recherche suspendue. Vérifiez le quota gratuit ou le délai TinyFish."
            )
        if trace["etat"] not in ("ok", "budget_atteint"):
            raise CollecteInterrompue(
                "Recherche interrompue. Vérifiez la réponse de TinyFish."
            )


def mission(role):
    return MISSIONS.get(role, "Aucun outil autorisé.")


def serveur(role, travail):
    if role not in MISSIONS:
        return "mcp_servers={}"
    args = ["-m", "enrich.prospection.outils_brouillons", role, str(travail)]
    return (
        "mcp_servers={enrich={command="
        + encoder(sys.executable)
        + ",args="
        + encoder(args)
        + ",enabled_tools="
        + encoder(sorted(OUTILS[role]))
        + ",required=true,startup_timeout_sec=60,tool_timeout_sec=150}}"
    )


def creer(role, travail):
    from mcp.server.fastmcp import FastMCP

    fiche = json.loads((travail / "prise.json").read_text())
    serveur_mcp = FastMCP("enrich")
    if role == "recherche":
        from .web_brouillons import Web

        service = Web(travail, fiche)
        serveur_mcp.tool()(service.search)
        serveur_mcp.tool()(service.fetch_content)
    else:
        raise PermissionError("Aucune capacité pour ce rôle")
    return serveur_mcp


if __name__ == "__main__":
    creer(sys.argv[1], Path(sys.argv[2])).run(transport="stdio")
