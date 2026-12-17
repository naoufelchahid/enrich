"""Lecture des expériences LinkedIn, limitée au contact du parcours en cours."""

import asyncio
import json
import os
import re
from pathlib import Path
from urllib.parse import unquote

from .journal import encoder

LIEN = re.compile(r"https?://(?:[a-z]{2,3}\.)?linkedin\.com/in/([\w-]+)", re.IGNORECASE)


async def lire_linkedin(outil, arguments):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    if outil not in {"search_people", "get_person_profile"}:
        raise PermissionError()
    home = Path.home()
    params = StdioServerParameters(
        command=str(home / ".local/bin/uvx"),
        args=["--offline", "mcp-server-linkedin==4.32.0"],
        env={
            "DISPLAY": os.getenv("DISPLAY", ":0"),
            "XAUTHORITY": str(home / ".Xauthority"),
        },
    )
    with open(os.devnull, "w") as erreurs:  # noqa: ASYNC230 - descripteur local sans stockage
        async with (
            stdio_client(params, errlog=erreurs) as (r, w),
            ClientSession(r, w) as session,
        ):
            await session.initialize()
            reponse = await session.call_tool(outil, arguments)
            if reponse.isError:
                raise RuntimeError("Lecture LinkedIn indisponible")
            return reponse.structuredContent or json.loads(reponse.content[0].text)


class LinkedIn:
    def __init__(self, travail, fiche):
        self.travail, self.fiche = travail, fiche
        lien = LIEN.fullmatch(
            unquote((fiche.get("linkedin") or "").split("?")[0].rstrip("/"))
        )
        self.profil = lien[1] if lien else None
        self.verrou = asyncio.Lock()

    async def lecture(self, outil, args):
        path = self.travail / (outil + ".json")
        async with self.verrou:
            if path.exists():
                cache = json.loads(path.read_text())
                if cache["args"] != args:
                    raise PermissionError("Un seul profil individuel par parcours")
                return cache["resultat"]
            try:
                async with asyncio.timeout(125):
                    rep = await lire_linkedin(outil, args)
                if not isinstance(rep, dict) or not isinstance(
                    rep.get("sections"), dict
                ):
                    raise TypeError("Réponse non exploitable")
                resultat = {"etat": "ok", "contenu": encoder(rep)[:28000]}
            except Exception:  # noqa: BLE001 - ne pas exposer les données du connecteur
                resultat = {
                    "etat": "indisponible",
                    "motif": "Profil non vérifié. Ne pas conclure à un départ.",
                }
            path.write_text(encoder({"args": args, "resultat": resultat}))
            return resultat

    async def search_people(self) -> dict:
        """Chercher uniquement le contact et son entreprise. Si le lien est connu, le réutiliser."""
        if self.profil:
            return {"etat": "lien_twenty", "linkedin_username": self.profil}
        if not self.fiche.get("nom") or not self.fiche.get("societe"):
            return {"etat": "identite_incomplete"}
        return await self.lecture(
            "search_people",
            {"keywords": self.fiche["nom"] + " " + self.fiche["societe"]},
        )

    async def get_person_profile(self, linkedin_username: str) -> dict:
        """Lire le profil attribuable au contact et sa section experience. Username ou URL du profil."""
        nom = unquote(linkedin_username.split("?")[0].rstrip("/"))
        lien = LIEN.fullmatch(nom)
        cible = lien[1] if lien else nom
        permis = {self.profil} if self.profil else set()
        if not permis:
            recherche = self.travail / "search_people.json"
            if recherche.exists():
                texte = json.loads(recherche.read_text())["resultat"].get("contenu", "")
                permis.update(LIEN.findall(unquote(texte)))
        if cible not in permis:
            raise PermissionError("Profil extérieur à la fiche et aux résultats")
        return await self.lecture(
            "get_person_profile", {"linkedin_username": cible, "sections": "experience"}
        )
