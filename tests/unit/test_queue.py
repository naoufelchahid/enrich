from concurrent.futures import ThreadPoolExecutor

from enrich.storage import Store


def test_concurrent_replay(storage):
    path = storage / "queue.db"
    queue = Store(path)
    with ThreadPoolExecutor(4) as pool:
        outcomes = list(pool.map(lambda _: queue.admit("ws", "a", {}, 1)[0], range(8)))
    assert sorted(outcomes) == [200] * 7 + [202]
    assert Store(path).admit("ws", "b", {}, 2)[1]["rank"] == 2
    first = queue.reserve(5, 300)
    assert (first["campaign_id"], first["start_deadline"]) == ("a", 305)
    assert Store(path).reserve(7, 300) == first


def test_existing_sqlite_migrates_without_resetting_fifo(tmp_path):
    import sqlite3

    from enrich.storage import Store

    path = tmp_path / "queue.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("""CREATE TABLE campaigns(rank INTEGER PRIMARY KEY AUTOINCREMENT,workspace TEXT,campaign_id TEXT,
          fingerprint TEXT,criteria TEXT,state TEXT,accepted REAL,reserved REAL,submission_key TEXT,token_hash TEXT,
          start_deadline REAL,started REAL,deadline REAL,finished REAL,run_id TEXT,reason TEXT,next_check REAL,
          interval INTEGER DEFAULT 1,snapshot TEXT DEFAULT '{}',UNIQUE(workspace,campaign_id))""")
        db.execute(
            "INSERT INTO campaigns(rank,workspace,campaign_id,started,state,submission_key) VALUES(7,'w','old',19,'failed','w/old')"
        )
        db.execute(
            "CREATE TABLE writes(rank INTEGER,operation TEXT,resolved INTEGER DEFAULT 0,PRIMARY KEY(rank,operation))"
        )
        db.execute("INSERT INTO writes VALUES(7,'email:old@example.test',1)")
    store = Store(path)
    row = store.get("w", "old")
    assert (row["rank"], row["started"], row["generation"], row["submission_key"]) == (
        7,
        19,
        1,
        "w/old",
    )
    with store.transaction() as db:
        assert tuple(
            db.execute("SELECT resolved,body,linked_id FROM writes").fetchone()
        ) == (1, None, None)


def test_worker_reopens_old_queue_without_qualified_proof(config_env):
    import json
    import sqlite3
    import time
    from unittest.mock import Mock
    from uuid import uuid4

    from enrich.config import Settings
    from enrich.run_data import progress
    from enrich.worker import Worker

    cfg = Settings.from_env(config_env)
    campaign, now = str(uuid4()), time.time()
    cfg.database_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(cfg.database_path) as db:
        db.execute("""CREATE TABLE campaigns(rank INTEGER PRIMARY KEY AUTOINCREMENT,workspace TEXT,campaign_id TEXT,
          fingerprint TEXT,criteria TEXT,state TEXT,accepted REAL,reserved REAL,submission_key TEXT,token_hash TEXT,
          start_deadline REAL,started REAL,deadline REAL,finished REAL,run_id TEXT,reason TEXT,next_check REAL,
          interval INTEGER DEFAULT 1,snapshot TEXT DEFAULT '{}',UNIQUE(workspace,campaign_id))""")
        db.execute(
            """INSERT INTO campaigns(rank,workspace,campaign_id,state,started,deadline,run_id)
                      VALUES(7,'ws',?,'running',?,?,'old-run')""",
            (campaign, now - 1, now + 30),
        )
    work = cfg.work_dir / campaign
    work.mkdir(parents=True)
    progress(
        work, activeStage="importation", confirmedStage="qualite", archive_id=campaign
    )
    runner = Mock()
    runner.observe.return_value = {"terminal": "failed"}
    store = Store(cfg.database_path)
    Worker(cfg, store, runner).tick(now)
    row = store.get("ws", campaign)
    assert (row["state"], row["rank"], row["started"]) == ("suspended", 7, now - 1)
    recovery = json.loads(row["snapshot"])["recovery"]
    assert recovery["recoverable"] is False and recovery["remaining"] is None
    assert store.resume_import("ws", campaign, 1, work)[0] == 409
    runner.submit.assert_not_called()
