"""Ordonnanceur local à un seul créneau partagé entre processus."""

import fcntl
import json
import logging
import sqlite3
import time
from datetime import UTC, datetime

import httpx

from .config import Settings
from .retention import maintain_archives
from .storage import Store


class Worker:
    def __init__(self, settings, store, runner, crm=None, *, graphes=None):
        self.graphes = graphes
        self.settings, self.store, self.runner = settings, store, runner

        self.crm = crm
        self.next_retention_check = 0

    def tick(self, now):
        with self.store.path.with_suffix(".worker.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
            if now >= self.next_retention_check:
                self.next_retention_check = now + 60
                try:
                    from .prospection.retention import purger

                    purger(self.store, datetime.fromtimestamp(now, UTC))
                except (OSError, sqlite3.Error, ValueError):
                    logging.getLogger(__name__).exception(
                        "Entretien de la prospection à reprendre"
                    )
                try:
                    maintain_archives(
                        self.settings.archive_dir,
                        self.store,
                        self.settings.workspace_id,
                        now,
                    )
                except (OSError, sqlite3.Error, ValueError):
                    logging.getLogger(__name__).exception(
                        "Entretien des archives à reprendre"
                    )
            try:
                self.store.cleanup_one(self.runner.cleanup)
            except (ConnectionError, OSError):
                pass
            if self.graphes:
                from .prospection.journal import Journal

                reprendre_graphes(
                    Journal(self.store),
                    self.graphes,
                    now,
                    espace=self.settings.workspace_id,
                )
            row = self.store.reserve(now, self.settings.start_timeout)
            if row:
                try:
                    self.advance(row, now)
                except (TimeoutError, ConnectionError):
                    return

    def advance(self, row, now):
        rank, state = row["rank"], row["state"]
        update = lambda **changes: self.store.transition(rank, **changes)
        progress_path = self.settings.work_dir / row["campaign_id"] / "progress.json"
        progress = (
            json.loads(progress_path.read_text()) if progress_path.exists() else {}
        )
        if progress and state != "reconciling":
            update(snapshot=progress)
        deadline = row["start_deadline"] if state == "starting" else row["deadline"]
        if state != "reconciling" and now >= deadline:
            reason = "start_timeout" if state == "starting" else "run_timeout"
            update(
                state="reconciling",
                reason=reason,
                token_hash=None,
                next_check=now,
                snapshot={
                    "failedStage": progress.get(
                        "activeStage",
                        "lancement" if state == "starting" else "execution",
                    )
                },
            )
            state = "reconciling"
        if state == "reconciling":
            if row["next_check"] and now < row["next_check"]:
                return
            delay = min(row["interval"], self.settings.reconcile_max_interval)
            update(
                next_check=now + delay,
                interval=min(delay * 2, self.settings.reconcile_max_interval),
            )
            run, absent = (
                (row["run_id"], False) if row["run_id"] else self.runner.lookup(row)
            )
            if run:
                update(run_id=run)
                if not self.runner.stopped(run):
                    self.runner.stop(run)
                    return
            if (absent or run) and self.restore_import(
                row, progress_path, progress, now
            ):
                return
            if (absent or run) and self.crm is not None:
                from .import_service import ImportService

                importer = ImportService(self.store, self.crm)
                for entry in self.store.uncertain(rank):
                    try:
                        importer.reconcile(entry)
                    except httpx.HTTPError:
                        continue
            if (absent or run) and not self.store.outstanding(rank):
                update(state="failed", finished=now, next_check=None)
            return
        run = row["run_id"]
        if not run:
            run = self.runner.submit(row)
            update(run_id=run)
            return
        observation = self.runner.observe(run)
        started = observation.get("started")
        if state == "starting":
            if started is None:
                if observation.get("terminal"):
                    update(
                        state="failed",
                        finished=now,
                        reason="start_failed",
                        token_hash=None,
                        snapshot=observation.get("snapshot", {}),
                    )
                return
            deadline = started + self.settings.run_timeout
            update(
                state="running",
                started=row["started"] if row["started"] is not None else started,
                deadline=deadline,
            )
            if now >= deadline:
                self.advance(self.store.get(row["workspace"], row["campaign_id"]), now)
                return
        if observation.get("snapshot"):
            update(snapshot=observation["snapshot"])
        terminal = observation.get("terminal")
        if terminal:
            if (
                terminal == "succeeded"
                and (
                    observation.get("snapshot", {}).get("proposedState")
                    or progress.get("proposedState")
                )
                == "partial"
            ):
                terminal = "partial"
            if terminal == "failed" and progress_path.is_file():
                progress = json.loads(progress_path.read_text())
                if progress.get("collectionError"):
                    update(reason=progress["collectionError"], snapshot=progress)
            if terminal == "failed" and progress.get("activeStage"):
                update(snapshot={"failedStage": progress["activeStage"]})
            if terminal == "succeeded" and progress.get("proposedState") == "suspended":
                update(
                    state="suspended",
                    reason=progress.get("recovery", {}).get("reason"),
                    token_hash=None,
                )
                return
            if terminal == "failed" and self.restore_import(
                row, progress_path, progress, now
            ):
                return
            if self.store.outstanding(rank):
                update(
                    state="reconciling",
                    reason="interrupted",
                    next_check=now,
                    token_hash=None,
                )
            else:
                update(state=terminal, finished=now, token_hash=None)

    def restore_import(self, row, progress_path, progress, now):
        from .run_data import qualified_batch

        if not (progress_path.parent / "qualified.json").is_file() and progress.get(
            "activeStage"
        ) not in ("importation", "verification_import"):
            return False
        try:
            qualified_batch(progress_path.parent, row["campaign_id"])
        except (OSError, ValueError, KeyError, sqlite3.Error):
            reason = "Lot qualifié indisponible"
            self.store.transition(
                row["rank"],
                state="suspended",
                token_hash=None,
                reason=reason,
                snapshot={
                    "recovery": {
                        "reason": reason,
                        "remaining": None,
                        "checks": row["checks"],
                        "recoverable": False,
                    }
                },
            )
        else:
            self.store.restore_generation(row["rank"], now)
        return True


def avancer_graphe(journal, transports, now, espace):
    from datetime import UTC, datetime

    from .prospection.lancements import achever, prochaine

    with journal.store.transaction() as db:
        row = prochaine(db, espace, datetime.fromtimestamp(now, UTC))
        if not row:
            return
        cle = row["cle"]
        port = transports[row["noeud"]]
        nouveau = row["etat"] == "prete"
        if nouveau:
            db.execute("UPDATE pr_etapes SET etat='incertaine' WHERE cle=?", (cle,))
    run = row["run"]
    try:
        if not run:
            run = (
                port.submit(cle, json.loads(row["entree"]))
                if nouveau
                else port.lookup(cle)
            )
            if not run:
                return
            with journal.store.transaction() as db:
                if not db.execute(
                    "UPDATE pr_etapes SET run=?,etat='lancee' WHERE cle=? AND run IS NULL AND resultat IS NULL",
                    (run, cle),
                ).rowcount:
                    return
        data = port.observe(run)
    except OSError:
        return
    if data is not None:
        with journal.store.transaction() as db:
            achever(db, row, run, data)


def reprendre_graphes(journal, transports, now, *, espace=None):
    """Observer uniquement les lancements décidés et persistés par le graphe."""
    from datetime import datetime

    from .prospection import etapes

    if espace:
        return avancer_graphe(journal, transports, now, espace)
    ref = journal.active()
    if not ref:
        return
    with journal.store.transaction() as db:
        row = db.execute(
            """SELECT e.cle,e.noeud,p.echeance FROM pr_etapes e JOIN pr_parcours p ON p.id=e.parcours
            WHERE e.execution=? AND e.revision=? AND e.noeud IN ('individuel','pilotage')
            AND p.retire=0 AND e.resultat IS NULL ORDER BY e.rowid LIMIT 1""",
            (ref.execution, ref.revision),
        ).fetchone()
    if (
        not row
        or row["echeance"]
        and datetime.fromisoformat(row["echeance"]).timestamp() > now
    ):
        return
    port = transports[row["noeud"]]
    cle = row["cle"]
    run = reveiller(journal, ref, cle, port)
    if run:
        try:
            resultat = port.observe(run)
        except OSError:
            return
        if resultat is not None:
            etapes.retour(journal, ref, cle, run, resultat)


def reveiller(journal, ref, cle, transport):
    """Réserver le lancement avant l'appel. Une absence dans list reste ambiguë."""
    from .prospection import etapes

    with journal.store.transaction() as db:
        row = etapes.obtenir(db, ref, cle)
        if row["run"]:
            return row["run"]
        nouveau = row["etat"] == "prete"
        if nouveau:
            db.execute("UPDATE pr_etapes SET etat='incertaine' WHERE cle=?", (cle,))
    try:
        run = (
            transport.submit(cle, json.loads(row["entree"]))
            if nouveau
            else transport.lookup(cle)
        )
    except (OSError, KeyError):
        return None
    if run:
        etapes.lier(journal, ref, cle, run)
    return run


def main():
    from .crm import Twenty
    from .zeroshot import Zeroshot

    cfg = Settings.from_env()
    store = Store(cfg.database_path)
    crm = Twenty(cfg)
    worker = Worker(cfg, store, Zeroshot(cfg), crm)
    while True:
        worker.tick(time.time())
        try:
            store.publish(crm)
        except httpx.HTTPError:
            pass
        time.sleep(1)


if __name__ == "__main__":
    main()
