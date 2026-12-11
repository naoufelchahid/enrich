"""Réconcilie le registre des archives et la projection durable de la campagne."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import UUID

from .run_data import archive_metadata


def maintain_archives(root, store, workspace, now):
    registry = root / "archives.sqlite"
    if not registry.is_file():
        return
    with closing(sqlite3.connect(registry)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        columns = {r[1] for r in db.execute("PRAGMA table_info(archives)")}
        if not columns:
            return
        if "projected_state" not in columns:
            db.execute("ALTER TABLE archives ADD COLUMN projected_state TEXT")
        entries = db.execute(
            """SELECT campaign,name,archived_at,expires_at FROM archives
               WHERE projected_state IS NULL OR (projected_state='Conservée' AND expires_at<=?)""",
            (now,),
        ).fetchall()
        db.commit()
        for campaign, name, archived, expiry in entries:
            directory = root / str(UUID(campaign))
            if Path(name).name != name or directory.is_symlink():
                raise ValueError("Référence d’archive invalide")
            path = directory / name
            if archived is None or expiry is None:
                try:
                    metadata = archive_metadata(path)
                except FileNotFoundError:
                    # L'intention de publication peut précéder le lien sur disque.
                    continue
                archived, expiry = metadata["archived_at"], metadata["expires_at"]
                # Garder la date même si le worker s'arrête juste après unlink.
                with db:
                    db.execute(
                        "UPDATE archives SET archived_at=?,expires_at=? WHERE campaign=?",
                        (archived, expiry, campaign),
                    )
            state = "Conservée"
            if now >= expiry:
                path.unlink(missing_ok=True)
                if directory.exists():
                    descriptor = os.open(directory, os.O_DIRECTORY)
                    try:
                        os.fsync(descriptor)
                    finally:
                        os.close(descriptor)
                state = "Purgée"
            # Une interruption entre les commits rejoue la même projection.
            if store.record_retention(workspace, campaign, archived, state):
                with db:
                    db.execute(
                        "UPDATE archives SET projected_state=? WHERE campaign=?",
                        (state, campaign),
                    )
