import json
import sqlite3
from uuid import uuid4

import pytest

from enrich.retention import maintain_archives
from enrich.run_data import archive_path, collect_rows
from enrich.storage import Store


@pytest.mark.parametrize("crash", ["after_link", "after_unlink", "none"])
def test_expiry_survives_interruption_and_is_idempotent(tmp_path, crash):
    campaign = str(uuid4())
    root = tmp_path / "archives"
    store = Store(tmp_path / "queue.sqlite")
    store.admit("ws", campaign, {}, 1)
    result = collect_rows(tmp_path, root, campaign, "test", [{"email": "abc@test"}])
    row = store.get("ws", campaign)
    store.transition(
        row["rank"],
        state="failed",
        finished=5,
        snapshot={
            "failedStage": "qualite",
            "counters": {"rows": 1},
            "createdPeople": [],
        },
    )
    path = archive_path(root, campaign)
    if crash == "after_link":
        with sqlite3.connect(root / "archives.sqlite") as db:
            db.execute("UPDATE archives SET archived_at=NULL,expires_at=NULL")
    maintain_archives(root, store, "ws", result["expires_at"] - 1)
    assert path.exists()
    assert json.loads(store.get("ws", campaign)["snapshot"])["retention"] == "Conservée"
    if crash == "after_unlink":
        path.unlink()
    maintain_archives(root, Store(store.path), "ws", result["expires_at"])
    assert not path.exists()
    final = store.get("ws", campaign)
    assert final["state"] == "failed" and final["finished"] == 5
    assert json.loads(final["snapshot"]) == {
        "failedStage": "qualite",
        "counters": {"rows": 1},
        "createdPeople": [],
        "archived_at": result["archived_at"],
        "retention": "Purgée",
    }
    with sqlite3.connect(store.path) as db:
        (version,) = db.execute("SELECT version FROM projection_versions").fetchone()
    maintain_archives(root, Store(store.path), "ws", result["expires_at"] + 86400)
    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT version FROM projection_versions").fetchone() == (
            version,
        )


def test_restart_between_unlink_and_projection_of_recovered_archive(
    tmp_path, monkeypatch
):
    campaign = str(uuid4())
    root = tmp_path / "archives"
    store = Store(tmp_path / "queue.sqlite")
    store.admit("ws", campaign, {}, 1)
    result = collect_rows(tmp_path, root, campaign, "archive", [])
    with sqlite3.connect(root / "archives.sqlite") as db:
        db.execute("UPDATE archives SET archived_at=NULL,expires_at=NULL")

    def interrupt(*args):
        raise ConnectionError("interruption")

    monkeypatch.setattr(store, "record_retention", interrupt)
    with pytest.raises(ConnectionError):
        maintain_archives(root, store, "ws", result["expires_at"])
    maintain_archives(root, Store(store.path), "ws", result["expires_at"] + 1)
    snapshot = json.loads(store.get("ws", campaign)["snapshot"])
    assert snapshot == {"retention": "Purgée", "archived_at": result["archived_at"]}
