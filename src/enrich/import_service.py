"""Écritures Twenty attribuées à une réservation du graphe."""

import fcntl
import json

from .crm import company_identity, email_key, map_record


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
        if self.reconcile(entry):
            return dict(entry, outcome="created")
        raise Unconfirmed

    def write(self, auth, kind, key, payload, existing=None, refused=False):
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
        entry, first = self.store.engage(auth, key, kind, identity, existing, refused)
        if not first or entry["resolved"]:
            return self.result(entry)
        outcome = self.crm.create(kind, entry["crm_id"], payload)
        self.store.settle(entry, outcome)
        return dict(entry, outcome=outcome)

    def contact(self, workspace, campaign, token, row):
        auth = workspace, campaign, token
        person = map_record(row, "people")
        key = "email:" + email_key(person)
        with self.store.path.with_suffix(".import.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            entry = self.store.entry(auth, key)
            if entry:
                return self.result(entry)["outcome"]
            existing = self.crm.find("people", person)
            refused = False
            if not existing:
                company = map_record(row, "companies")
                domain, uid = company_identity(company)
                if domain or uid:
                    company_key = "domain:" + domain if domain else "linkedin:" + uid
                    entry = self.store.entry(auth, company_key)
                    if entry:
                        entry = self.result(entry)
                    else:
                        found = self.crm.find("companies", company)
                        entry = self.write(
                            auth, "companies", company_key, company, found
                        )
                    refused = entry["outcome"] == "refused"
                    person["companyId"] = entry["crm_id"]
            return self.write(auth, "people", key, person, existing, refused)["outcome"]
