"""Ordonnanceur local à un seul créneau partagé entre processus."""

import fcntl
import json
import time
import logging
import sqlite3

import httpx

from .config import Settings
from .storage import Store
from .retention import maintain_archives


class Worker:
    def __init__(self, settings, store, runner, crm=None):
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
            update(state="running", started=started, deadline=deadline)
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
            if self.store.outstanding(rank):
                update(
                    state="reconciling",
                    reason="interrupted",
                    next_check=now,
                    token_hash=None,
                )
            else:
                update(state=terminal, finished=now, token_hash=None)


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
