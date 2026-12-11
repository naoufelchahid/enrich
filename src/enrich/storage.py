"""File FIFO et projections persistantes, partagées par l'API et le worker."""

import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from .criteria import fingerprint, validate


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS campaigns(
                rank INTEGER PRIMARY KEY AUTOINCREMENT, workspace TEXT, campaign_id TEXT,
                fingerprint TEXT, criteria TEXT, state TEXT, accepted REAL, reserved REAL,
                submission_key TEXT, token_hash TEXT, start_deadline REAL, started REAL,
                deadline REAL, finished REAL, run_id TEXT, reason TEXT, next_check REAL,
                interval INTEGER DEFAULT 1, snapshot TEXT DEFAULT '{}',
                UNIQUE(workspace,campaign_id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS projections(
                workspace TEXT, campaign_id TEXT, payload TEXT, PRIMARY KEY(workspace,campaign_id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS projection_versions(
                workspace TEXT, campaign_id TEXT, version INTEGER, PRIMARY KEY(workspace,campaign_id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS writes(
                rank INTEGER, operation TEXT, resolved INTEGER DEFAULT 0, PRIMARY KEY(rank,operation))""")

            db.execute("""CREATE TABLE IF NOT EXISTS cleanup(
                rank INTEGER PRIMARY KEY REFERENCES campaigns(rank))""")
            columns = {r["name"] for r in db.execute("PRAGMA table_info(writes)")}
            for name in ("kind", "crm_id", "payload", "outcome"):
                if name not in columns:
                    db.execute(f"ALTER TABLE writes ADD COLUMN {name} TEXT")

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        finally:
            db.close()

    def get(self, workspace, campaign):
        with self.transaction() as db:
            row = db.execute(
                "SELECT * FROM campaigns WHERE workspace=? AND campaign_id=?",
                (workspace, campaign),
            ).fetchone()
            return dict(row) if row else None

    @staticmethod
    def _project(db, row):
        snapshot = json.loads(row["snapshot"])
        snapshot.update(
            {
                k: row[k]
                for k in (
                    "state",
                    "run_id",
                    "reason",
                    "accepted",
                    "started",
                    "finished",
                )
            }
        )
        Store._enqueue(db, row["workspace"], row["campaign_id"], snapshot)

    @staticmethod
    def _enqueue(db, workspace, campaign, snapshot):
        version = db.execute(
            """INSERT INTO projection_versions VALUES(?,?,1)
            ON CONFLICT(workspace,campaign_id) DO UPDATE SET version=version+1 RETURNING version""",
            (workspace, campaign),
        ).fetchone()[0]
        snapshot["projectionVersion"] = version
        db.execute(
            "INSERT OR REPLACE INTO projections VALUES(?,?,?)",
            (workspace, campaign, json.dumps(snapshot)),
        )

    def admit(self, workspace, campaign, criteria, now):
        effective = validate(criteria)
        digest = fingerprint(effective)
        with self.transaction() as db:
            args = (workspace, campaign)
            query = "SELECT * FROM campaigns WHERE workspace=? AND campaign_id=?"
            row = db.execute(query, args).fetchone()
            if row:
                return (200 if row["fingerprint"] == digest else 409), dict(row)
            db.execute(
                """INSERT INTO campaigns(workspace,campaign_id,fingerprint,criteria,state,accepted,submission_key)
                       VALUES(?,?,?,?,'queued',?,?)""",
                (*args, digest, json.dumps(effective), now, f"{workspace}/{campaign}"),
            )
            row = db.execute(query, args).fetchone()
            blocked = db.execute(
                "SELECT reason FROM campaigns WHERE state='reconciling'"
            ).fetchone()
            projected = dict(row)
            if blocked:
                projected["reason"] = blocked["reason"]
            self._project(db, projected)
            return 202, dict(row)

    def refuse(self, workspace, campaign):
        with self.transaction() as db:
            args = (workspace, campaign)
            if db.execute(
                "SELECT 1 FROM campaigns WHERE workspace=? AND campaign_id=?", args
            ).fetchone():
                return False
            self._enqueue(
                db,
                *args,
                {"state": "failed", "reason": "launch", "failedStage": "lancement"},
            )
            return True

    def reserve(self, now, timeout):
        with self.transaction() as db:
            active = db.execute(
                "SELECT * FROM campaigns WHERE state IN ('starting','running','reconciling')"
            ).fetchone()
            if active:
                return dict(active)
            row = db.execute(
                "SELECT * FROM campaigns WHERE state='queued' ORDER BY rank LIMIT 1"
            ).fetchone()
            if not row:
                return None
            # Le fichier privé est créé avant de publier la réservation.
            directory = self.path.parent / "run-tokens"
            directory.mkdir(mode=0o700, exist_ok=True)
            token = secrets.token_urlsafe(32)
            path = directory / str(row["rank"])
            with os.fdopen(
                os.open(
                    path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600
                ),
                "w",
            ) as stream:
                stream.write(token)
                stream.flush()
                os.fsync(stream.fileno())
            db.execute(
                """UPDATE campaigns SET state='starting',reserved=?,start_deadline=?,token_hash=?
                       WHERE rank=?""",
                (
                    now,
                    now + timeout,
                    hashlib.sha256(token.encode()).hexdigest(),
                    row["rank"],
                ),
            )
            row = db.execute(
                "SELECT * FROM campaigns WHERE rank=?", (row["rank"],)
            ).fetchone()
            self._project(db, row)
            return dict(row)

    def record_retention(self, workspace, campaign, archived, state):
        with self.transaction() as db:
            row = db.execute(
                "SELECT * FROM campaigns WHERE workspace=? AND campaign_id=?",
                (workspace, campaign),
            ).fetchone()
            if row is None:
                return False
            snapshot = json.loads(row["snapshot"])
            if (
                snapshot.get("archived_at") == archived
                and snapshot.get("retention") == state
            ):
                return True
            snapshot.update(archived_at=archived, retention=state)
            encoded = json.dumps(snapshot)
            db.execute(
                "UPDATE campaigns SET snapshot=? WHERE rank=?", (encoded, row["rank"])
            )
            self._project(db, dict(row) | {"snapshot": encoded})
            return True

    def transition(self, rank, **changes):
        with self.transaction() as db:
            row = db.execute("SELECT * FROM campaigns WHERE rank=?", (rank,)).fetchone()
            if row["state"] in ("failed", "succeeded", "partial"):
                return
            if (
                changes.get("state") in ("failed", "succeeded", "partial")
                and db.execute(
                    "SELECT 1 FROM writes WHERE rank=? AND resolved=0", (rank,)
                ).fetchone()
            ):
                changes.update(
                    state="reconciling",
                    reason="interrupted",
                    token_hash=None,
                    finished=None,
                    next_check=None,
                )
            if (
                changes.get("state")
                in ("failed", "succeeded", "partial", "reconciling")
                and db.execute(
                    "SELECT 1 FROM writes WHERE rank=? AND kind IS NOT NULL", (rank,)
                ).fetchone()
            ):
                summary = self.tally(db, rank)
                snapshot = json.loads(row["snapshot"]) | changes.get("snapshot", {})
                snapshot["counters"] = (
                    snapshot.get("counters", {}) | summary["counters"]
                )
                snapshot["createdPeople"] = summary["createdPeople"]
                if changes["state"] == "reconciling":
                    snapshot["failedStage"] = "importation"
                changes["snapshot"] = snapshot
            if "snapshot" in changes:
                saved = json.loads(row["snapshot"])
                if saved.get("retention") == "Purgée":
                    changes["snapshot"].update(
                        retention="Purgée", archived_at=saved["archived_at"]
                    )
                changes["snapshot"] = json.dumps(
                    json.loads(row["snapshot"]) | changes["snapshot"]
                )
            if all(row[field] == value for field, value in changes.items()):
                return
            assignments = ",".join(f"{field}=?" for field in changes)
            db.execute(
                f"UPDATE campaigns SET {assignments} WHERE rank=?",
                (*changes.values(), rank),
            )
            updated = db.execute(
                "SELECT * FROM campaigns WHERE rank=?", (rank,)
            ).fetchone()
            if updated["state"] in ("failed", "succeeded", "partial"):
                db.execute("INSERT OR IGNORE INTO cleanup VALUES(?)", (rank,))
            self._project(db, updated)
            if updated["state"] == "reconciling" or row["state"] == "reconciling":
                for waiting in db.execute(
                    "SELECT * FROM campaigns WHERE state='queued'"
                ):
                    projection = dict(waiting)
                    projection["reason"] = (
                        updated["reason"] if updated["state"] == "reconciling" else None
                    )
                    self._project(db, projection)

        if changes.get("state") in ("failed", "succeeded", "partial"):
            (self.path.parent / "run-tokens" / str(rank)).unlink(missing_ok=True)

    @staticmethod
    def authorized(db, workspace, campaign, token, now=None):
        row = db.execute(
            "SELECT * FROM campaigns WHERE workspace=? AND campaign_id=?",
            (workspace, campaign),
        ).fetchone()
        digest = hashlib.sha256(token.encode()).hexdigest()
        if not row or not secrets.compare_digest(row["token_hash"] or "", digest):
            raise PermissionError
        now = time.time() if now is None else now
        if row["state"] == "starting" and now < row["start_deadline"]:
            raise BlockingIOError("run_start_pending")
        if row["state"] != "running" or not row["run_id"] or now >= row["deadline"]:
            raise PermissionError
        return row["rank"]

    def begin_write(self, workspace, campaign, token, operation, now):
        with self.transaction() as db:
            rank = self.authorized(db, workspace, campaign, token, now)
            return bool(
                db.execute(
                    "INSERT OR IGNORE INTO writes(rank,operation) VALUES(?,?)",
                    (rank, operation),
                ).rowcount
            )

    def entry(self, auth, operation):
        with self.transaction() as db:
            rank = self.authorized(db, *auth)
            row = db.execute(
                "SELECT * FROM writes WHERE rank=? AND operation=?", (rank, operation)
            ).fetchone()
            return dict(row) if row else None

    def engage(self, auth, operation, kind, payload, existing=None, refused=False):
        with self.transaction() as db:
            rank = self.authorized(db, *auth)
            outcome = "existing" if existing else "refused" if refused else None
            inserted = db.execute(
                """INSERT OR IGNORE INTO writes(rank,operation,kind,payload,crm_id,outcome,resolved)
                   VALUES(?,?,?,?,?,?,?)""",
                (
                    rank,
                    operation,
                    kind,
                    json.dumps(payload),
                    existing or str(uuid4()),
                    outcome,
                    int(outcome is not None),
                ),
            ).rowcount
            row = db.execute(
                "SELECT * FROM writes WHERE rank=? AND operation=?", (rank, operation)
            ).fetchone()
            return dict(row), bool(inserted)

    def settle(self, entry, outcome):
        with self.transaction() as db:
            db.execute(
                """UPDATE writes SET outcome=?,resolved=1 WHERE rank=? AND operation=?
                AND resolved=0 AND EXISTS (SELECT 1 FROM campaigns WHERE rank=writes.rank
                AND state IN ('running','reconciling'))""",
                (outcome, entry["rank"], entry["operation"]),
            )

    def uncertain(self, rank):
        with self.transaction() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM writes WHERE rank=? AND resolved=0 AND kind IS NOT NULL",
                    (rank,),
                )
            ]

    @staticmethod
    def tally(db, rank):
        counts = dict(
            created_people=0,
            created_companies=0,
            existing_contacts=0,
            import_refusals=0,
            created_with_linkedin=0,
        )
        people = []
        for row in db.execute(
            "SELECT * FROM writes WHERE rank=? AND resolved=1 ORDER BY rowid", (rank,)
        ):
            kind, outcome = row["kind"], row["outcome"]
            if kind == "people":
                if outcome == "created":
                    counts["created_people"] += 1
                    people.append(row["crm_id"])
                    counts["created_with_linkedin"] += bool(
                        json.loads(row["payload"]).get("linkedinLink")
                    )
                elif outcome == "existing":
                    counts["existing_contacts"] += 1
                elif outcome == "refused":
                    counts["import_refusals"] += 1
            elif kind == "companies" and outcome == "created":
                counts["created_companies"] += 1
        return {"counters": counts, "createdPeople": people}

    def totals(self, auth):
        with self.transaction() as db:
            return self.tally(db, self.authorized(db, *auth))

    def resolve_write(self, rank, operation):
        with self.transaction() as db:
            db.execute(
                "UPDATE writes SET resolved=1 WHERE rank=? AND operation=?",
                (rank, operation),
            )

    def outstanding(self, rank):
        with self.transaction() as db:
            return (
                db.execute(
                    "SELECT 1 FROM writes WHERE rank=? AND resolved=0", (rank,)
                ).fetchone()
                is not None
            )

    def cleanup_one(self, remove):
        with self.transaction() as db:
            row = db.execute(
                "SELECT c.* FROM campaigns c JOIN cleanup USING(rank) ORDER BY rank LIMIT 1"
            ).fetchone()
        if row:
            remove(dict(row))
            (self.path.parent / "run-tokens" / str(row["rank"])).unlink(missing_ok=True)
            with self.transaction() as db:
                db.execute("DELETE FROM cleanup WHERE rank=?", (row["rank"],))

    def publish(self, crm):
        with self.transaction() as db:
            row = db.execute(
                "SELECT * FROM projections ORDER BY rowid LIMIT 1"
            ).fetchone()
        if row is None:
            return
        crm.project(row["workspace"], row["campaign_id"], json.loads(row["payload"]))
        with self.transaction() as db:
            db.execute(
                "DELETE FROM projections WHERE workspace=? AND campaign_id=? AND payload=?",
                (row["workspace"], row["campaign_id"], row["payload"]),
            )
