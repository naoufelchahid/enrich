"""Écritures Twenty attribuées à une réservation du graphe."""

import fcntl
import json

import httpx

from .crm import ValidationRefusal, company_identity, email_key, map_record


class Unconfirmed(Exception):
    pass


class ImportService:
    def __init__(self, store, crm):
        self.store, self.crm = store, crm

    def reconcile(self, entry):
        if self.crm.confirm(
            entry["kind"], entry["crm_id"], json.loads(entry["payload"])
        ):
            self.store.settle(entry, "created")
            return True
        return False

    def result(self, entry):
        if entry["resolved"]:
            return entry
        raise Unconfirmed

    def write(
        self, auth, kind, key, payload, existing=None, refused=False, source_rank=None
    ):
        if kind == "people":
            identity = {
                "emails": {"primaryEmail": email_key(payload)},
                "linkedinLink": bool(payload.get("linkedinLink")),
            }
        else:
            domain, uid = company_identity(payload)
            identity = {
                "domainName": {"primaryLinkUrl": domain},
                "sectorLinkedinUid": uid,
            }
        entry, first = self.store.engage(
            auth, key, kind, identity, existing, refused, payload, source_rank
        )
        if not first and entry["outcome"] == "retry":
            with self.store.transaction() as db:
                self.store.authorized(db, *auth)
                db.execute(
                    "UPDATE writes SET resolved=0,outcome=NULL,absence=NULL,quiescent=NULL WHERE rank=? AND operation=?",
                    (entry["rank"], key),
                )
            payload = json.loads(entry["body"])
            if existing:
                # Une fiche a pu apparaître depuis la dernière observation d’absence.
                outcome, linked = self.crm.inspect_write(kind, entry["crm_id"], payload)
                if outcome not in ("existing", "created"):
                    raise Unconfirmed
                self.store.settle(entry, outcome, linked_id=linked)
                return dict(entry, outcome=outcome, linked_id=linked)
        elif not first or entry["resolved"]:
            return self.result(entry)
        try:
            outcome = self.crm.create(kind, entry["crm_id"], payload)
        except ValidationRefusal as exc:
            self.store.settle(entry, "refused", reason=str(exc))
            return dict(entry, outcome="refused")
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout):
            # Le transport n’a engagé aucun POST sur une connexion.
            with self.store.transaction() as db:
                db.execute(
                    "UPDATE writes SET quiescent=1 WHERE rank=? AND operation=? AND resolved=0",
                    (entry["rank"], key),
                )
            raise
        self.store.settle(entry, outcome)
        return dict(entry, outcome=outcome)

    def find(self, auth, kind, key, payload, source_rank):
        try:
            return self.crm.find(kind, payload)
        except httpx.HTTPError:
            # La lecture préalable a échoué avant tout POST. Le vérificateur
            # doit pouvoir borner cet épisode même après un redémarrage.
            entry, first = self.store.engage(
                auth, key, kind, payload, source_rank=source_rank, lookup=True
            )
            if not first and entry["outcome"] == "retry":
                with self.store.transaction() as db:
                    self.store.authorized(db, *auth)
                    db.execute(
                        "UPDATE writes SET outcome=NULL,resolved=0,absence=NULL WHERE rank=? AND operation=?",
                        (entry["rank"], key),
                    )
            raise

    def contact(self, workspace, campaign, token, row, source_rank=None):
        auth = workspace, campaign, token
        person = map_record(row, "people", campaign)
        key = "email:" + email_key(person)
        with self.store.path.with_suffix(".import.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            entry = self.store.entry(auth, key)
            if entry and entry["outcome"] != "retry":
                return self.result(entry)["outcome"]
            # Une campagne ne franchit jamais une écriture antérieure incertaine.
            with self.store.transaction() as db:
                rank = self.store.authorized(db, *auth)
                pending = db.execute(
                    "SELECT operation FROM writes WHERE rank=? AND resolved=0 ORDER BY rowid LIMIT 1",
                    (rank,),
                ).fetchone()
            if pending and pending["operation"] != key:
                domain, uid = company_identity(map_record(row, "companies"))
                company_key = "domain:" + domain if domain else "linkedin:" + uid
                if pending["operation"] != company_key:
                    raise Unconfirmed
            existing = self.find(auth, "people", key, person, source_rank)
            refused = False
            if not existing:
                company = map_record(row, "companies", campaign)
                domain, uid = company_identity(company)
                if domain or uid:
                    company_key = "domain:" + domain if domain else "linkedin:" + uid
                    entry = self.store.entry(auth, company_key)
                    if entry and entry["outcome"] != "retry":
                        entry = self.result(entry)
                    else:
                        found = self.find(
                            auth, "companies", company_key, company, source_rank
                        )
                        entry = self.write(
                            auth,
                            "companies",
                            company_key,
                            company,
                            found,
                            source_rank=source_rank,
                        )
                    refused = entry["outcome"] == "refused"
                    person["companyId"] = entry.get("linked_id") or entry["crm_id"]
            return self.write(
                auth, "people", key, person, existing, refused, source_rank
            )["outcome"]
