"""Frontière interne. Les commandes métier s'enregistrent par histoire."""

import json
from base64 import urlsafe_b64decode, urlsafe_b64encode
from binascii import Error
from datetime import UTC, date, datetime
from hmac import compare_digest
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field

from .brouillons import Commande, catalogue, piloter
from .capacite import disponible
from .enveloppes import Ferme
from .journal import Conflit, Journal, encoder
from .plan import Plan, enregistrer, lire_plan
from .preuves import detail
from .reports import suivi as projection
from .ressources import remplacer
from .revue import versions
from .selection import liste, modifier

Id = Annotated[str, Field(min_length=1, pattern=r"^[a-zA-Z0-9_-]+$")]


class Personne(Ferme):
    id: Id
    version: int = Field(ge=0)


class Selection(Ferme):
    operation: Id
    personnes: list[Personne] = Field(min_length=1)
    action: Literal["selectionner", "retirer"]


class Resolution(Ferme):
    operation: Id
    revision: int = Field(gt=0)
    preuve: str = Field(min_length=1)
    version: Id | None = None


def monter(app, settings, store):
    Journal(store)
    services = app.state.prospection = {}
    espace = settings.workspace_id

    def resoudre(db, body, id):
        p = db.execute(
            "SELECT * FROM pr_parcours WHERE id=? AND workspace=?", (id, espace)
        ).fetchone()
        if not p or p["revision"] != body.revision or not body.preuve.strip():
            raise Conflit()
        if p["transmission"] in ("engagee", "incertain"):
            return {"revision": body.revision, "suite": "rapprocher"}
        if p["etape"] != "examen" or p["motif"] != "Profil retiré" or not body.version:
            raise Conflit()
        remplacer(db, p, body.revision, body.version)
        return {"revision": body.revision + 1, "suite": "controler_cible"}

    services["resolution"] = resoudre
    services["selection"] = lambda db, b: modifier(db, espace, settings.account_id, b)
    services["plan"] = lambda db, b: enregistrer(db, espace, b)

    def lire(espace):
        with store.transaction() as db:
            return lire_plan(db, espace).vue()

    def tableau(espace, jour, curseur, droits):
        with store.transaction() as db:
            plan = lire_plan(db, espace)
            try:
                jour = (
                    date.fromisoformat(jour).isoformat()
                    if jour
                    else datetime.now(UTC)
                    .astimezone(ZoneInfo(plan.fuseau or "UTC"))
                    .date()
                    .isoformat()
                )
                start = int(urlsafe_b64decode(curseur).decode()) if curseur else 0
                if start < 0:
                    raise ValueError()
            except (ValueError, Error, UnicodeError):
                raise HTTPException(422) from None
            rows = liste(db, espace, droits)
            counts = {}
            for row in rows:
                statut = row["statut"]
                counts[statut] = counts.get(statut, 0) + 1

            def cursor(n):
                return urlsafe_b64encode(str(n).encode()).decode()

            return {
                "jour": jour,
                "solde": disponible(db, jour, plan.plafond)
                if plan.vue()["actif"]
                else 0,
                "prets": counts.get("Prêt à envoyer", 0),
                "actifs": counts.get("En traitement", 0),
                "acceptes": db.execute(
                    """SELECT count(*) FROM pr_tentatives t JOIN pr_parcours p ON p.id=t.parcours
                WHERE p.workspace=? AND t.jour=? AND p.personne IN (SELECT value FROM json_each(?)) AND json_extract(t.resultat,'$.issue')='accepte'""",
                    (espace, jour, encoder(sorted(droits))),
                ).fetchone()[0],
                "suspensions": counts.get("À examiner", 0),
                "incidents": sum(
                    bool(
                        r["report"] == "en_attente"
                        or r["statut"] == "Incident expéditeur"
                    )
                    for r in rows
                ),
                "personnes": rows[start : start + 50],
                "curseur": cursor(start + 50) if len(rows) > start + 50 else None,
            }

    services.update(lire_plan=lire, suivi=tableau)

    def autoriser(request: Request):
        h = request.headers
        if not compare_digest(
            h.get("authorization", "").encode(),
            ("Bearer " + settings.service_secret).encode(),
        ):
            raise HTTPException(401)
        if h.get("x-workspace") != espace or h.get("x-member") != settings.account_id:
            raise HTTPException(403)
        return set(h.get("x-personnes", "").split(","))

    droits_requis = Depends(autoriser)
    router = APIRouter(prefix="/prospection", dependencies=[Depends(autoriser)])

    def executer(route, body, id=None):
        contenu = encoder([route, id, body.model_dump()])
        try:
            with store.transaction() as db:
                args = (espace, body.operation)
                old = db.execute(
                    "SELECT * FROM pr_commandes WHERE espace=? AND operation=?", args
                ).fetchone()
                if old:
                    if contenu != old["contenu"]:
                        raise Conflit()
                    return json.loads(old["reponse"])
                if route not in services:
                    raise HTTPException(503)
                result = services[route](db, body, *([id] if id else []))
                db.execute(
                    "INSERT INTO pr_commandes VALUES(?,?,?,?)",
                    (*args, contenu, encoder(result)),
                )
                return result
        except Conflit:
            raise HTTPException(409) from None

    @router.post("/selection")
    def selection(body: Selection, droits=droits_requis):
        ids = {p.id for p in body.personnes}
        if len(ids) != len(body.personnes):
            raise HTTPException(422)
        if not ids <= droits:
            raise HTTPException(403)
        return executer("selection", body)

    @router.get("/personnes/{id}/parcours")
    def historique(id: Id, droits=droits_requis, parcours: str | None = None):
        if id not in droits:
            raise HTTPException(403)
        with store.transaction() as db:
            rows = db.execute(
                """SELECT id,revision,etape,motif,echeance,report FROM pr_parcours
            WHERE workspace=? AND personne=? AND (? IS NULL OR id=?) ORDER BY generation DESC""",
                (espace, id, parcours, parcours),
            ).fetchall()
            if not rows and parcours:
                raise HTTPException(404)
            return [
                dict(r)
                | detail(db, r["id"], r["revision"])
                | {"messages": versions(db, r["id"]), "suivi": projection(db, r)}
                for r in rows
            ]

    @router.post("/parcours/{id}/resolution")
    def resolution(id: Id, body: Resolution, droits=droits_requis):
        with store.transaction() as db:
            row = db.execute(
                "SELECT personne FROM pr_parcours WHERE workspace=? AND id=?",
                (espace, id),
            ).fetchone()
            if not row:
                raise HTTPException(404)
            if row[0] not in droits:
                raise HTTPException(403)
        return executer("resolution", body, id)

    @router.put("/plan")
    def configurer(body: Plan):
        return executer("plan", body)

    @router.get("/plan")
    def plan():
        if "lire_plan" not in services:
            raise HTTPException(503)
        return services["lire_plan"](espace)

    @router.get("/suivi")
    def suivi(jour: str = "", curseur: str | None = None, droits=droits_requis):
        if "suivi" not in services:
            raise HTTPException(503)
        return services["suivi"](espace, jour, curseur, droits)

    @router.post("/brouillons")
    def brouillons(body: Commande, droits=droits_requis):
        try:
            lot = catalogue(settings)
            with store.transaction() as db:
                return piloter(db, settings, body, droits, lot)
        except Conflit:
            raise HTTPException(409) from None
        except (OSError, httpx.HTTPError):
            raise HTTPException(503) from None

    app.include_router(router)
