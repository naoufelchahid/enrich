"""Lecture TinyFish. Le modèle choisit une étape, jamais une requête libre."""

import asyncio
import json
import re
import time
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Literal
from urllib.parse import unquote, urlsplit

import httpx

from enrich.storage import Store

from .journal import encoder
from .recherche import programme
from .tinyfish import Regulateur

CONFIG = Path.home() / ".config/enrich"


def cle():
    token = (CONFIG / "tinyfish.key").read_text().strip()
    accord = (CONFIG / "tinyfish-hobby.sha256").read_text().strip()
    if not token or sha256(token.encode()).hexdigest() != accord:
        raise ValueError("Forfait Hobby à vérifier")
    return token


async def quota(regulateur, maintenant, produit):
    """Lecture du compteur du compte et réservation locale, sans recrédit en cours de période."""
    if produit == "search":
        debut = maintenant.replace(minute=0, second=0, microsecond=0)
        fin = debut + timedelta(hours=1)
        limite, outil = 500, "get_search_usage"
    else:
        debut = maintenant.replace(hour=0, minute=0, second=0, microsecond=0)
        fin = debut + timedelta(days=1)
        limite, outil = 1000, "list_fetch_usage"
    total = 0
    args = {"start_after": debut.isoformat(), "limit": 100}
    vus = set()
    for _ in range(limite // 100):
        reponse = await tinyfish(outil, args)
        if reponse.get("owner") != "me" or not isinstance(reponse.get("items"), list):
            return False
        # Certains relevés Fetch incluent des lectures antérieures au filtre.
        for item in reponse["items"]:
            stamp = datetime.fromisoformat(item["created_at"])
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=UTC)
            total += int(debut <= stamp < fin)
        if total >= limite or reponse.get("has_more") is False:
            break
        curseur = reponse.get("next_cursor")
        if (
            reponse.get("has_more") is not True
            or not isinstance(curseur, str)
            or not curseur
            or curseur in vus
        ):
            return False
        vus.add(curseur)
        args = {**args, "cursor": curseur}
    else:
        return False
    with regulateur.store.transaction() as db:
        db.execute(
            """INSERT INTO pr_quota(compte,produit,solde,fin) VALUES(?,?,?,?)
            ON CONFLICT(compte,produit) DO UPDATE SET
            solde=CASE WHEN pr_quota.fin=excluded.fin THEN min(pr_quota.solde,excluded.solde)
                       ELSE excluded.solde END,fin=excluded.fin""",
            (regulateur.compte, produit, max(0, limite - total), fin.timestamp()),
        )
    return True


async def verifier_quota(controle, produit):
    try:
        async with asyncio.timeout(50):
            return await quota(controle, datetime.now(UTC), produit)
    except Exception:  # noqa: BLE001 - Un relevé illisible ne permet aucune dépense.
        return False


async def tinyfish(produit, args):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    token = cle()
    if produit == "fetch_content":
        args = {"urls": [args["url"]], "format": "markdown", "links": True}
    elif produit not in {"search", "list_fetch_usage", "get_search_usage"}:
        raise PermissionError()
    async with (
        httpx.AsyncClient(
            headers={"Authorization": "Bearer " + token},
            timeout=60,
        ) as client,
        streamable_http_client("https://agent.tinyfish.ai/mcp", http_client=client) as (
            reader,
            writer,
            _,
        ),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        rep = await session.call_tool(produit, args)
        texte = "\n".join(item.text for item in rep.content if item.type == "text")
        if produit in {"list_fetch_usage", "get_search_usage"}:
            return {} if rep.isError else json.loads(texte)
        if rep.isError:
            if "free_allowance_exhausted" in texte:
                return {"etat": "epuise"}
            if re.search(r"429|rate.limit", texte, re.IGNORECASE):
                retry = re.search(r"retry.after\D{0,6}(\d+)", texte, re.IGNORECASE)
                return {"etat": "limite", "retry": int(retry[1]) if retry else None}
            raise RuntimeError("Erreur TinyFish")
        return {
            "etat": "ok",
            "contenu": texte[:24000],
            "consultation": datetime.now(UTC).isoformat(),
        }


def url_publique(url):
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    u = urlsplit(url)
    if (
        not u.hostname
        or u.username is not None
        or u.port not in (None, 80, 443)
        or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", u.hostname)
        or u.hostname.endswith((".local", ".internal", ".localhost", ".linkedin.com"))
        or u.hostname == "linkedin.com"
        or u.query
        or u.fragment
        or re.search(r"[@\\\s]", unquote(url))
    ):
        raise ValueError("URL non autorisée")
    return url


class Web:
    def __init__(self, travail, fiche):
        self.travail, self.fiche = travail, fiche
        self.urls = set()
        if fiche.get("site"):
            try:
                self.urls.add(url_publique(fiche["site"]).rstrip("/"))
            except ValueError:
                pass

    def regulateur(self):
        return Regulateur(Store(self.travail.parent / "quota-web.sqlite"), "brouillons")

    async def get_research_budget(self) -> dict:
        """Vérifie les quotas gratuits et le budget sans consommer de recherche.
        Un solde null est inconnu. retry_after indique le délai en secondes.
        """
        controle = self.regulateur()
        verifies = set()
        for produit in ("search", "fetch_content"):
            if await verifier_quota(controle, produit):
                verifies.add(produit)
        bilan = controle.bilan(self.fiche["id"], time.time(), verifies)
        (self.travail / "budget.json").write_text(encoder(bilan))
        return bilan

    async def search(
        self,
        etape: Literal[
            "site",
            "recrutement",
            "presse",
            "salons",
            "appels",
            "partenaires",
            "federations",
        ],
        langue: Literal["fr", "en"] = "fr",
    ) -> dict:
        """Recherche au Maroc sur l'entreprise du dossier. Choisir une étape, français par défaut."""
        nom = self.fiche["societe"]
        if etape == "site":
            args = {
                "query": f'"{nom}" Maroc',
                "purpose": "Identifier le site officiel",
                "language": langue,
                "location": "MA",
                "domain_type": "web",
            }
        else:
            args = next(
                a for k, _, a in programme(nom, None, {}, langue=langue) if k == etape
            )
        return await self.appel(etape, "search", args)

    async def fetch_content(self, url: str) -> dict:
        """Consulter une URL du site Twenty ou un lien déjà retourné, sans paramètres."""
        url = url_publique(url).rstrip("/")
        if url not in self.urls:
            raise ValueError("Lien absent des sources autorisées")
        return await self.appel("page", "fetch_content", {"url": url})

    async def appel(self, etape, produit, args):
        controle = self.regulateur()
        if not await verifier_quota(controle, produit):
            return self.trace({"etat": "attente", "motif": "quota gratuit non vérifié"})
        while True:
            op = controle.reserver(
                self.fiche["id"],
                etape,
                produit,
                args,
                time.time(),
                interdits=[self.fiche.get("nom")],
            )
            if op["etat"] != "attente" or not op["prochain"]:
                break
            delai = op["prochain"] - time.time()
            if delai > 10:
                break
            await asyncio.sleep(max(0, delai))
        if op["etat"] == "ok":
            resultat = op["resultat"]
        elif op["etat"] == "reserve":
            try:
                async with asyncio.timeout(85):
                    resultat = await tinyfish(produit, args)
            except Exception:  # noqa: BLE001 - coût impossible à confirmer
                controle.terminer(op, time.time(), "incertain")
                return self.trace(
                    {"etat": "panne", "motif": "appel TinyFish non confirmé"}
                )
            etat = resultat["etat"]
            controle.terminer(
                op,
                time.time(),
                "ok" if etat == "ok" else "limite",
                resultat=resultat,
                retry=resultat.get("retry"),
            )
            if etat == "epuise":
                with controle.store.transaction() as db:
                    db.execute(
                        "UPDATE pr_quota SET solde=0 WHERE compte=? AND produit=?",
                        (controle.compte, produit),
                    )
            if etat != "ok":
                return self.trace({"etat": "attente", "motif": etat})
        else:
            return self.trace(op)
        for lien in re.findall(r'https?://[^\s"<>\)]+', resultat["contenu"]):
            try:
                self.urls.add(url_publique(lien).rstrip("/"))
            except ValueError:
                continue
        return self.trace(resultat)

    def trace(self, resultat):
        (self.travail / "web.json").write_text(encoder({"etat": resultat["etat"]}))
        return resultat
