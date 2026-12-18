"""Serveur MCP local dédié à une seule fiche et un seul rôle de brouillon."""

import json
import sys
from pathlib import Path

from .capacites import OUTILS
from .journal import encoder

LECTURE_PERSONA = """Vérifie le profil via get_person_profile (experience) si le lien Twenty existe, sinon search_people puis get_person_profile sur une correspondance unique. N’ouvre aucun profil ambigu. Compare le nom et l’employeur actuel. Une lecture indisponible reste une inconnue. Cite la source consultée, distingue toujours les hypothèses. Les deux étapes partagent la même lecture."""
MISSIONS = {
    "angle": "Appelle classer_angles avec les quatre candidats puis restitue exactement les candidats évalués. L'identifiant est fourni automatiquement par le serveur. Le graphe vérifie le classement.",
    "identification": LECTURE_PERSONA,
    "persona": LECTURE_PERSONA,
    "recherche": """Appelle obligatoirement search (étape site, recrutement ou presse) et fetch_content pour les pages disponibles via le régulateur local. Choisis une étape du programme marocain, sans transmettre de données personnelles. Lis les pages utiles. N'invente aucune donnée si le quota est inconnu. En cas d'attente ou de panne, retourne cet état au graphe.""",
}


class CollecteInterrompue(RuntimeError):
    """Message public sans données techniques ni personnelles."""


def verifier_collecte(travail, role, reponse=None):
    if role in MISSIONS:
        refus = travail / f"refus_mcp_{role}"
        if reponse:
            sortie = json.loads(reponse)
            motif = str(sortie.get("motif") or "").casefold()
            if any(
                code in motif
                for code in (
                    "mcp_approbation_requise",
                    "mcp tool call requires approval",
                    "approbation est requise",
                    "approval policy is never",
                )
            ):
                refus.touch()
        if refus.exists():
            raise CollecteInterrompue(
                f"{role.capitalize()} · Appel MCP bloqué par une demande "
                "d’approbation en mode autonome. Vérifiez les droits de cet outil."
            )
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
        " Si le moteur refuse un appel pour approbation requise, retourne "
        "etat panne, motif MCP_APPROBATION_REQUISE et resultat null."
    )


def serveur(role, travail):
    if role not in MISSIONS:
        return "mcp_servers={}"
    outils = sorted(OUTILS["persona" if role == "identification" else role])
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
    serveur_mcp = FastMCP("enrich")
    if role == "recherche":
        from .web_brouillons import Web

        service = Web(travail, fiche)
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
