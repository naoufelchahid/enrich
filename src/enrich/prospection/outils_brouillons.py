"""Serveur MCP local dédié à une seule fiche et un seul rôle de brouillon."""

import json
import sys
from pathlib import Path

from .capacites import OUTILS
from .journal import encoder
from .traces_outils import noter, outils_brouillons

LECTURE_PERSONA = """Vérifie le profil via get_person_profile (experience) si le lien Twenty existe, sinon search_people puis get_person_profile sur une correspondance unique. N’ouvre aucun profil ambigu. Compare le nom et l’employeur actuel. Une lecture indisponible reste une inconnue. Cite la source consultée, distingue toujours les hypothèses. Les deux étapes partagent la même lecture."""
MISSIONS = {
    "angle": "Appelle classer_angles avec les quatre candidats puis restitue exactement les candidats évalués. L'identifiant est fourni automatiquement par le serveur. Le graphe vérifie le classement.",
    "identification": LECTURE_PERSONA,
    "persona": LECTURE_PERSONA,
    "recherche": """En mode brouillon, trois outils sont autorisés sur le serveur MCP enrich. Commence par appeler get_research_budget sans argument, même si aucun quota ne figure dans l’entrée. Ce troisième outil de contrôle complète les deux outils de collecte décrits plus haut. Ce contrôle local fournit le budget et les autorisations. Si un outil est autorisé, utilise search ou fetch_content selon les sources disponibles. Consulter le budget seul ne constitue pas une recherche. Le régulateur revérifie et réserve avant chaque opération. Respecte retry_after en secondes et ne dépense rien sur un produit dont le solde est inconnu. Choisis les recherches et les pages selon les pistes disponibles, sans transmettre de données personnelles. Un résultat vide est une limite à signaler, pas une panne. N'invente aucune donnée si le quota est inconnu. En cas d'attente ou de panne, retourne cet état au graphe.""",
}


class CollecteInterrompue(RuntimeError):
    """Message public sans données techniques ni personnelles."""


def verifier_collecte(travail, role):
    if role == "persona":
        fiche = json.loads((travail / "prise.json").read_text())
        if (
            fiche.get("nom")
            and fiche.get("societe")
            and not any(
                (travail / f"{outil}.json").exists() for outil in OUTILS["persona"]
            )
        ):
            raise CollecteInterrompue(
                "Identification interrompue. Aucune lecture LinkedIn observée."
            )
    if role == "recherche":
        path = travail / "web.json"
        budget = travail / "budget.json"
        if not path.exists() and budget.exists():
            b = json.loads(budget.read_text())
            if b["review_required"]:
                raise CollecteInterrompue(
                    "Recherche en attente de vérification d’un appel antérieur."
                )
            if not b["dossier_budget_remaining"]:
                raise CollecteInterrompue(
                    "Recherche arrêtée. Budget du dossier atteint."
                )
            if not (b["search_allowed"] or b["fetch_allowed"]):
                raise CollecteInterrompue(
                    "Recherche suspendue. Vérifiez le quota gratuit ou le délai TinyFish."
                )
            raise CollecteInterrompue(
                "Budget vérifié. Aucun appel Search ou Fetch observé."
            )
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
    if role not in MISSIONS:
        return "Aucun outil autorisé."
    return MISSIONS[role] + (
        " Ne déduis jamais un refus des permissions affichées. Ne signale que des erreurs réellement reçues après appel."
    )


def serveur(role, travail):
    if role not in MISSIONS:
        return "mcp_servers={}"
    outils = sorted(outils_brouillons(role))
    autorisations = ",".join(
        f'{encoder(nom)}={{approval_mode="approve"}}' for nom in outils
    )
    args = ["-m", "enrich.prospection.outils_brouillons", role, str(travail)]
    return (
        "mcp_servers={enrich={command="
        + encoder(sys.executable)
        + ",args="
        + encoder(args)
        + ",enabled_tools="
        + encoder(outils)
        + ",tools={"
        + autorisations
        + "}"
        + ",required=true,startup_timeout_sec=60,tool_timeout_sec=150}}"
    )


def creer(role, travail):
    from mcp.server.fastmcp import FastMCP

    fiche = json.loads((travail / "prise.json").read_text())

    class ServeurTrace(FastMCP):
        async def call_tool(self, name, arguments):
            resultat = await super().call_tool(name, arguments)
            # Une réponse vide ou indisponible atteste aussi un usage.
            noter(travail, role, name)
            return resultat

    serveur_mcp = ServeurTrace("enrich")
    if role == "recherche":
        from .web_brouillons import Web

        service = Web(travail, fiche)
        serveur_mcp.tool()(service.get_research_budget)
        serveur_mcp.tool()(service.search)
        serveur_mcp.tool()(service.fetch_content)
    elif role in ("identification", "persona"):
        from .linkedin_brouillons import LinkedIn

        service = LinkedIn(travail, fiche)
        serveur_mcp.tool()(service.search_people)
        serveur_mcp.tool()(service.get_person_profile)
    elif role == "angle":
        from .classement import ANGLES, classer_angles
        from .ressources_brouillons import Candidat

        @serveur_mcp.tool(name="classer_angles")
        def classer(candidats: list[Candidat]) -> dict:
            """Classe une piste de chaque type, selon les preuves, le poste et les hypothèses."""
            if sorted(x.angle for x in candidats) != sorted(ANGLES):
                raise ValueError("Quatre angles distincts requis")
            choix = [c.model_dump() for c in candidats]
            resultat = classer_angles(choix, parcours_id=fiche["id"])
            (travail / "classement.json").write_text(encoder(resultat))
            return resultat
    else:
        raise PermissionError("Aucune capacité pour ce rôle")
    return serveur_mcp


if __name__ == "__main__":
    creer(sys.argv[1], Path(sys.argv[2])).run(transport="stdio")
