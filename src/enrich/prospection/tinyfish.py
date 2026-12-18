"""Réserver avant l'appel. Un coût incertain reste débité."""

import json
from math import ceil
from uuid import uuid4

from .journal import Conflit, encoder

PLAFOND_DOSSIER = 20


class Regulateur:
    def __init__(self, store, compte):
        self.store, self.compte = store, compte
        with store.transaction() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS pr_quota(compte,produit,solde,fin,prochain DEFAULT 0,delai DEFAULT 5,PRIMARY KEY(compte,produit))"""
            )
            db.execute(
                """CREATE TABLE IF NOT EXISTS pr_appels(id PRIMARY KEY,compte,dossier,rang,etape,produit,args,etat,resultat,instant)"""
            )

    def quota(self, produit, solde, fin):
        if solde is not None and (type(solde) != int or solde < 0):
            raise ValueError("Solde")
        with self.store.transaction() as db:
            db.execute(
                """INSERT INTO pr_quota(compte,produit,solde,fin) VALUES(?,?,?,?)
            ON CONFLICT(compte,produit) DO UPDATE SET solde=excluded.solde,fin=excluded.fin""",
                (self.compte, produit, solde, fin),
            )

    def bilan(self, dossier, instant, verifies=()):
        """Photographie indicative. Seul reserver peut autoriser une dépense."""
        with self.store.transaction() as db:
            lignes = db.execute(
                "SELECT etat,produit,etape FROM pr_appels WHERE compte=? AND dossier=? ORDER BY rowid",
                (self.compte, dossier),
            ).fetchall()
            quotas = {
                q["produit"]: q
                for q in db.execute(
                    "SELECT * FROM pr_quota WHERE compte=?", (self.compte,)
                )
            }
        reste = max(0, PLAFOND_DOSSIER - sum(r["etat"] != "limite" for r in lignes))
        examen = any(r["etat"] in ("reserve", "incertain") for r in lignes)
        reprise = lignes[-1] if lignes and lignes[-1]["etat"] == "limite" else None
        prochain = max((q["prochain"] for q in quotas.values()), default=0)
        bilan = {
            "dossier_budget_remaining": reste,
            "retry_after": ceil(prochain - instant) if prochain > instant else None,
            "review_required": examen,
            "resume": (
                {"product": reprise["produit"], "step": reprise["etape"]}
                if reprise
                else None
            ),
        }
        for produit, nom in (("search", "search"), ("fetch_content", "fetch")):
            q = quotas.get(produit)
            solde = (
                q["solde"]
                if produit in verifies and q and q["fin"] and q["fin"] > instant
                else None
            )
            bilan[nom + "_remaining"] = solde
            bilan[nom + "_allowed"] = bool(
                reste
                and solde
                and not examen
                and prochain <= instant
                and (not reprise or reprise["produit"] == produit)
            )
        return bilan

    def reserver(self, dossier, etape, produit, args, instant, *, interdits=()):
        brut = encoder(args)
        if "@" in brut or any(x.casefold() in brut.casefold() for x in interdits if x):
            raise ValueError("Donnée personnelle")
        if produit == "search":
            if (
                not {"purpose", "query", "location", "language", "domain_type"}
                <= args.keys()
                or args["language"] not in ("fr", "en")
                or args["location"] != "MA"
            ):
                raise ValueError("Requête")
        elif (
            produit != "fetch_content"
            or set(args) != {"url"}
            or not args["url"].startswith(("https://", "http://"))
        ):
            raise ValueError("URL")
        with self.store.transaction() as db:
            rows = db.execute(
                "SELECT * FROM pr_appels WHERE compte=? AND dossier=? ORDER BY rang",
                (self.compte, dossier),
            ).fetchall()
            for r in rows:
                meme = r["produit"] == produit and r["args"] == brut
                if meme and r["etat"] == "ok":
                    return {"etat": "ok", "resultat": json.loads(r["resultat"])}
                if r["etat"] in ("reserve", "incertain"):
                    return {"etat": "examen", "operation": r["id"]}
            if (
                rows
                and rows[-1]["etat"] == "limite"
                and (rows[-1]["args"], rows[-1]["produit"]) != (brut, produit)
            ):
                raise Conflit("Reprendre la même opération")
            rang = sum(r["etat"] != "limite" for r in rows) + 1
            if rang > PLAFOND_DOSSIER:
                return {"etat": "budget_atteint"}
            q = db.execute(
                "SELECT * FROM pr_quota WHERE compte=? AND produit=?",
                (self.compte, produit),
            ).fetchone()
            if not q or not q["solde"] or not q["fin"] or instant >= q["fin"]:
                return {"etat": "attente", "prochain": None}
            prochain = db.execute(
                "SELECT max(prochain) FROM pr_quota WHERE compte=?", (self.compte,)
            ).fetchone()[0]
            if instant < prochain:
                return {"etat": "attente", "prochain": prochain}
            id = uuid4().hex
            db.execute(
                "UPDATE pr_quota SET solde=solde-1,prochain=? WHERE compte=? AND produit=?",
                (instant + 5, self.compte, produit),
            )
            db.execute(
                "INSERT INTO pr_appels VALUES(?,?,?,?,?,?,?,'reserve',NULL,?)",
                (id, self.compte, dossier, rang, etape, produit, brut, instant),
            )
            return {"etat": "reserve", "id": id, "rang": rang}

    def terminer(self, op, instant, etat, *, retry=None, resultat=None):
        if etat not in ("ok", "limite", "incertain"):
            raise ValueError(etat)
        with self.store.transaction() as db:
            r = db.execute(
                "SELECT * FROM pr_appels WHERE id=? AND compte=? AND etat='reserve'",
                (op["id"], self.compte),
            ).fetchone()
            if not r:
                raise Conflit("Réservation absente")
            db.execute(
                "UPDATE pr_appels SET etat=?,resultat=? WHERE id=?",
                (etat, encoder(resultat), op["id"]),
            )
            if etat == "limite":
                db.execute(
                    """UPDATE pr_quota SET solde=solde+1,delai=max(5,coalesce(?,delai*2)),
                prochain=max(prochain,?+max(5,coalesce(?,delai*2))) WHERE compte=? AND produit=? AND fin>?""",
                    (retry, instant, retry, self.compte, r["produit"], r["instant"]),
                )
