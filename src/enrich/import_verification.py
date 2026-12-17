"""Décider de la suite d'un lot qualifié à partir des écritures durables."""

import fcntl
import json
import sqlite3
import time

import httpx

from .crm import company_identity, email_key, map_record
from .run_data import qualified_batch, work_db


def historical_body(leads, db, entry):
    """Retrouver la première source admissible et uniquement un lien déjà soldé."""
    identity = json.loads(entry["payload"] or "{}")
    existing_people = {
        row[0]
        for row in db.execute(
            "SELECT operation FROM writes WHERE rank=? AND kind='people' AND outcome='existing' AND resolved=1",
            (entry["rank"],),
        )
    }
    seen = set()
    for source_rank, address, raw in leads.execute(
        "SELECT rank,address,raw FROM leads WHERE category='ok' ORDER BY rank"
    ):
        if address in seen:
            continue
        seen.add(address)
        if entry["kind"] == "companies" and "email:" + address in existing_people:
            continue
        row = json.loads(raw)
        company = map_record(row, "companies")
        domain, uid = company_identity(company)
        company_key = "domain:" + domain if domain else "linkedin:" + uid
        if entry["kind"] == "companies" and entry["operation"] == company_key:
            if company_identity(identity) != (domain, uid):
                return None
            return source_rank, company
        if entry["kind"] != "people":
            continue
        person = map_record(row, "people")
        if entry["operation"] != "email:" + email_key(person):
            continue
        if email_key(identity) != email_key(person) or (
            "linkedinLink" in identity
            and bool(identity["linkedinLink"]) != bool(person.get("linkedinLink"))
        ):
            return None
        if domain or uid:
            linked = db.execute(
                """SELECT coalesce(linked_id,crm_id) FROM writes WHERE rank=? AND operation=?
                                   AND resolved=1 AND outcome IN ('created','existing')""",
                (entry["rank"], company_key),
            ).fetchone()
            if not linked:
                return None
            person["companyId"] = linked[0]
        return source_rank, person
    return None


def verify_import(store, crm, auth, work, max_interval):
    with store.path.with_suffix(".import.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with store.transaction() as db:
            rank = store.authorized(db, *auth)
            row = db.execute("SELECT * FROM campaigns WHERE rank=?", (rank,)).fetchone()
            checks = row["checks"]
            now = time.time()
            pending = db.execute(
                """SELECT * FROM writes WHERE rank=? AND resolved=0
                                  ORDER BY cast(source_rank AS integer),rowid LIMIT 1""",
                (rank,),
            ).fetchone()
            operation = pending["operation"] if pending else None
            reason = ""
            try:
                batch = qualified_batch(work, auth[1])
                with work_db(work, batch) as leads:
                    addresses = {
                        r[0]
                        for r in leads.execute(
                            "SELECT DISTINCT address FROM leads WHERE category='ok'"
                        )
                    }
            except (OSError, ValueError, KeyError, sqlite3.Error):
                return {
                    "decision": "suspend",
                    "reason": "Lot qualifié indisponible",
                    "operation": operation,
                    "remaining": None,
                    "recoverable": False,
                    **store.tally(db, rank),
                    "checks": checks,
                }
            if (
                pending
                and pending["body"] is None
                and pending["kind"]
                and pending["outcome"] != "lookup"
            ):
                with work_db(work, batch) as leads:
                    restored = historical_body(leads, db, pending)
                if restored:
                    source_rank, body = restored
                    db.execute(
                        "UPDATE writes SET source_rank=?,body=? WHERE rank=? AND operation=?",
                        (source_rank, json.dumps(body), rank, operation),
                    )
                    pending = db.execute(
                        "SELECT * FROM writes WHERE rank=? AND operation=?",
                        (rank, operation),
                    ).fetchone()
            delay = 0
            if checks >= 3 and pending:
                decision = "suspend"
                reason = "Écriture CRM à confirmer"
            elif pending and pending["outcome"] != "retry":
                if row["next_check"] and now < row["next_check"]:
                    delay = row["next_check"] - now
                    decision = "recheck"
                else:
                    outcome, identity = "uncertain", None
                    if pending["kind"] and pending["payload"]:
                        try:
                            outcome, identity = crm.inspect_write(
                                pending["kind"],
                                pending["crm_id"],
                                json.loads(pending["body"] or pending["payload"]),
                            )
                        except httpx.HTTPError:
                            reason = "CRM indisponible"
                    if outcome == "absent" and pending["outcome"] == "lookup":
                        # Seule une recherche a été engagée. Repasser par l’importateur
                        # pour construire le corps complet, y compris le lien entreprise.
                        db.execute(
                            "DELETE FROM writes WHERE rank=? AND operation=?",
                            (rank, operation),
                        )
                        decision, checks = "resume", 0
                    elif outcome in ("created", "existing"):
                        if pending["outcome"] == "lookup":
                            outcome = "existing"
                        db.execute(
                            "UPDATE writes SET resolved=1,outcome=?,linked_id=? WHERE rank=? AND operation=?",
                            (outcome, identity, rank, operation),
                        )
                        decision, checks = "resume", 0
                    elif (
                        outcome == "absent"
                        and pending["absence"]
                        and pending["quiescent"]
                        and pending["body"]
                    ):
                        db.execute(
                            "UPDATE writes SET outcome='retry',resolved=1 WHERE rank=? AND operation=?",
                            (rank, operation),
                        )
                        decision, checks = "resume", 0
                    else:
                        checks += 1
                        db.execute(
                            "UPDATE writes SET absence=? WHERE rank=? AND operation=?",
                            (
                                "1"
                                if outcome == "absent" and pending["quiescent"]
                                else None,
                                rank,
                                operation,
                            ),
                        )
                        decision = "suspend" if checks >= 3 else "recheck"
                        if outcome == "absent" and not pending["body"]:
                            reason = "Corps historique introuvable pour cette écriture"
                        reason = reason or "Écriture CRM à confirmer"
                        delay = (
                            min(2 ** (checks - 1), max_interval)
                            if decision == "recheck"
                            else 0
                        )
            else:
                decision, checks = "resume", 0
            settled = {
                r[0]
                for r in db.execute(
                    "SELECT operation FROM writes WHERE rank=? AND kind='people' AND resolved=1 AND outcome IN ('existing','created','refused')",
                    (rank,),
                )
            }
            remaining = sum("email:" + address not in settled for address in addresses)
            if decision == "resume" and remaining == 0:
                decision = "close"
            result = {
                "decision": decision,
                "checks": checks,
                "remaining": remaining,
                "operation": operation,
                "reason": reason,
                "delay": delay,
                "generation": row["generation"],
            }
            totals = store.tally(db, rank)
            result.update(totals)
            snapshot = json.loads(row["snapshot"])
            snapshot.update(recovery=result, createdPeople=totals["createdPeople"])
            counters = (
                batch["counters"] | snapshot.get("counters", {}) | totals["counters"]
            )
            counters["remaining"] = remaining
            counters["uncertain_operations"] = db.execute(
                "SELECT count(*) FROM writes WHERE rank=? AND resolved=0", (rank,)
            ).fetchone()[0]
            if counters.get("good_contacts") is not None:
                counters["batch_duplicates"] = counters["good_contacts"] - len(
                    addresses
                )
            snapshot["counters"] = counters
            db.execute(
                "UPDATE campaigns SET checks=?,next_check=?,snapshot=? WHERE rank=?",
                (checks, now + delay if delay else None, json.dumps(snapshot), rank),
            )
            store._project(
                db,
                db.execute("SELECT * FROM campaigns WHERE rank=?", (rank,)).fetchone(),
            )
            return result
