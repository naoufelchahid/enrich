"""Archive durable et jeu de travail isolé par exécution."""

import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID

from enrich.nodes.protocol import resolve_artifact

COVERAGE = ("email", "linkedin", "job_title", "company_domain")


def archive_path(root, campaign):
    root = Path(root)
    with closing(sqlite3.connect(root / "archives.sqlite")) as db:
        record = db.execute(
            "SELECT name FROM archives WHERE campaign=?", (str(UUID(campaign)),)
        ).fetchone()
    if not record:
        raise FileNotFoundError("Archive inconnue")
    path = root / str(UUID(campaign)) / record[0]
    if not path.is_file():
        raise FileNotFoundError("Archive indisponible")
    return path


def archive_metadata(path):
    published = path.stat().st_mtime
    return {
        "archived_at": published,
        "expires_at": published + 30 * 86400,
        "retention": "Conservée",
    }


def present(value):
    return value is not None and (not isinstance(value, str) or bool(value.strip()))


def work_db(work, previous):
    return closing(sqlite3.connect(resolve_artifact(work, previous["artifacts"]["db"])))


def collect_rows(work, archive_root, campaign, name, rows):
    campaign = str(UUID(campaign))
    directory = Path(archive_root) / campaign
    directory.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^\w-]+", "_", name).strip("_")[:60] or "campagne"
    # Inscrire le chemin avant la publication pour que la purge retrouve le
    # fichier même après un arrêt entre le lien atomique et la sortie du nœud.
    with (
        closing(sqlite3.connect(Path(archive_root) / "archives.sqlite")) as registry,
        registry,
    ):
        registry.execute(
            "CREATE TABLE IF NOT EXISTS archives(campaign TEXT PRIMARY KEY, name TEXT NOT NULL, archived_at REAL, expires_at REAL)"
        )
        registry.execute(
            "INSERT OR IGNORE INTO archives(campaign,name) VALUES(?,?)",
            (campaign, stem + ".json"),
        )
        (filename,) = registry.execute(
            "SELECT name FROM archives WHERE campaign=?", (campaign,)
        ).fetchone()
    path = directory / filename
    if not path.exists():
        with NamedTemporaryFile(
            dir=directory, delete=False, mode="w", encoding="utf-8"
        ) as stream:
            tmp = Path(stream.name)
            try:
                stream.write("[")
                for index, row in enumerate(rows):
                    if not isinstance(row, dict):
                        raise ValueError("Ligne Apify invalide")
                    if index:
                        stream.write(",")
                    json.dump(row, stream, ensure_ascii=False, allow_nan=False)
                stream.write("]")
                stream.flush()
                os.fsync(stream.fileno())
                try:
                    os.link(tmp, path)
                except FileExistsError:
                    pass
            finally:
                tmp.unlink(missing_ok=True)
        descriptor = os.open(directory, os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    metadata = archive_metadata(path)
    with (
        closing(sqlite3.connect(Path(archive_root) / "archives.sqlite")) as registry,
        registry,
    ):
        registry.execute(
            "UPDATE archives SET archived_at=?, expires_at=? WHERE campaign=?",
            (metadata["archived_at"], metadata["expires_at"], campaign),
        )
    received = json.loads(path.read_text(encoding="utf-8"))
    for row in received:
        if set(row) == {"error"} and present(row["error"]):
            reason = "Leads Finder a renvoyé une erreur lors de la collecte."
            if (
                row["error"]
                == "Users on the free Apify plan can run the actor through the UI and not via other methods."
            ):
                reason = "Le forfait gratuit Apify autorise Leads Finder uniquement depuis l’interface Apify."
            progress(
                work,
                activeStage="collecte",
                collectionError=reason,
                archive_id=campaign,
                counters={"rows": 0},
                **metadata,
            )
            raise RuntimeError(reason)
    coverage = {
        field: sum(present(row.get(field)) for row in received) for field in COVERAGE
    }
    result = {
        "campaign_id": campaign,
        "stage": "collecte",
        "archive_id": campaign,
        "artifacts": {"db": "leads.sqlite"},
        "counters": {"rows": len(received), "coverage": coverage},
        **metadata,
    }
    with work_db(work, result) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS leads(rank INTEGER PRIMARY KEY, raw TEXT NOT NULL, address TEXT, category TEXT)"
        )
        db.execute("DELETE FROM leads")
        db.executemany(
            "INSERT INTO leads(rank,raw) VALUES(?,?)",
            ((i, json.dumps(row)) for i, row in enumerate(received)),
        )
    return result


def cleanup_work(root, campaign):
    import shutil

    work = resolve_artifact(root, str(UUID(campaign)))
    if work.is_dir():
        shutil.rmtree(work)


def progress(work, **updates):
    path = Path(work) / "progress.json"
    current = json.loads(path.read_text()) if path.exists() else {}
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(current | updates))
    temporary.replace(path)


def qualified_batch(work, campaign):
    work = Path(work)
    saved = work / "qualified.json"
    if saved.is_file():
        batch = json.loads(saved.read_text())
    else:
        progress_data = json.loads((work / "progress.json").read_text())
        if progress_data.get("archive_id") != campaign or progress_data.get(
            "confirmedStage"
        ) not in ("qualite", "importation"):
            raise ValueError("Qualification historique non démontrée")
        database = resolve_artifact(work, "leads.sqlite")
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("SELECT address,payload FROM verdicts LIMIT 0")
            incomplete = db.execute(
                """SELECT EXISTS(
                    SELECT 1 FROM leads WHERE address IS NOT NULL AND (
                        category IS NULL OR (category='ok' AND address NOT IN (
                            SELECT address FROM verdicts WHERE address IS NOT NULL GROUP BY address
                            HAVING min(json_extract(payload, '$.result') IS 'ok') = 1
                        ))
                    )
                )"""
            ).fetchone()[0]
            if incomplete:
                raise ValueError("Verdicts historiques incomplets")
        batch = {
            "campaign_id": campaign,
            "stage": "qualite",
            "artifacts": {"db": "leads.sqlite"},
            "archive_id": campaign,
            "counters": progress_data.get("counters", {}),
        }
        with NamedTemporaryFile(mode="w", dir=work, delete=False) as checkpoint:
            json.dump(batch, checkpoint)
        Path(checkpoint.name).replace(saved)

    if batch["campaign_id"] != campaign or batch["stage"] != "qualite":
        raise ValueError("Lot qualifié étranger")
    path = resolve_artifact(work, batch["artifacts"]["db"])
    if not path.is_file():
        raise FileNotFoundError("Base qualifiée manquante")
    return batch
