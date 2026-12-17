from unittest.mock import Mock

import pytest

from enrich.config import Settings
from enrich.storage import Store
from enrich.worker import Worker


@pytest.mark.parametrize("late", [False, True])
def test_uncertain_expiry_and_restart(config_env, late):
    cfg = Settings.from_env(
        config_env | {"ENRICH_START_TIMEOUT": "3", "ENRICH_RECONCILE_MAX_INTERVAL": "2"}
    )
    queue = Store(cfg.database_path)
    for name in ["a", "b"]:
        queue.admit("ws", name, {}, 0)
    runner = Mock()
    runner.submit.side_effect = TimeoutError
    runner.lookup.return_value = (None, False)
    runner.stopped.return_value = False

    def tick(now):
        Worker(cfg, Store(cfg.database_path), runner).tick(now)

    tick(0)
    tick(3)
    tick(4)
    assert queue.get("ws", "a")["next_check"] == 6
    tick(5)
    assert queue.get("ws", "b")["state"] == "queued"
    assert runner.submit.call_count == 1
    runner.lookup.return_value = ("late", False) if late else (None, True)
    tick(6)
    if late:
        runner.stop.assert_called_once_with("late")
        runner.stopped.return_value = True
        tick(8)
    runner.submit.side_effect = None
    runner.submit.return_value = "b-run"
    tick(9)
    assert runner.submit.call_count == 2
    assert queue.get("ws", "a")["state"] == "failed"
    assert queue.get("ws", "b")["run_id"] == "b-run"


@pytest.mark.parametrize("terminal", ["failed", "succeeded"])
def test_terminal_starts_next(config_env, terminal):
    cfg = Settings.from_env(config_env)
    q = Store(cfg.database_path)
    for campaign in ["a", "b"]:
        q.admit("ws", campaign, {}, 1)
    runner = Mock()
    runner.submit.side_effect = ["run-a", "run-b"]
    runner.observe.return_value = {
        "started": 2,
        "terminal": terminal,
        "snapshot": {"counters": {"rows": 5}},
    }
    for now in (1, 4, 5):
        Worker(cfg, q, runner).tick(now)
    assert q.get("ws", "a")["state"] == terminal
    assert q.get("ws", "b")["run_id"] == "run-b"
    assert runner.submit.call_count == 2


def test_expiry_with_inflight_mutation(config_env):
    cfg = Settings.from_env(config_env | {"ENRICH_RUN_TIMEOUT": "3"})
    q = Store(cfg.database_path)
    q.admit("ws", "a", {}, 1)
    q.admit("ws", "b", {}, 2)
    runner = Mock()
    runner.submit.side_effect = ["run-a", "run-b"]
    runner.observe.return_value = {"started": 2, "snapshot": {"counters": {"rows": 7}}}
    runner.stopped.return_value = True
    w = Worker(cfg, q, runner)
    w.tick(1)
    w.tick(3)
    token = (cfg.database_path.parent / "run-tokens" / "1").read_text()
    assert q.begin_write("ws", "a", token, "person", 4)
    with pytest.raises(PermissionError):
        q.begin_write("ws", "a", token, "new", 5)
    w.tick(5)
    assert q.get("ws", "a")["state"] == "reconciling"
    assert q.get("ws", "b")["run_id"] is None
    q.resolve_write(1, "person")
    w.tick(6)
    before = q.get("ws", "a")
    q.transition(1, state="succeeded")
    assert q.get("ws", "a") == before
    assert before["state"] == "failed" and '"rows": 7' in before["snapshot"]
    w.tick(7)
    assert q.get("ws", "b")["run_id"] == "run-b"


def test_waiting_projection_and_retry_deadline_survive_restart(config_env):
    cfg = Settings.from_env(
        config_env | {"ENRICH_START_TIMEOUT": "1", "ENRICH_RECONCILE_MAX_INTERVAL": "4"}
    )
    store = Store(cfg.database_path)
    runner = Mock()
    runner.submit.side_effect = TimeoutError
    runner.lookup.return_value = (None, False)
    store.admit("ws", "a", {}, 0)
    worker = Worker(cfg, store, runner)
    worker.tick(0)
    worker.tick(1)
    store.admit("ws", "b", {}, 1)
    crm = Mock()
    store.publish(crm)
    store.publish(crm)
    snapshots = {args[0][1]: args[0][2] for args in crm.project.call_args_list}
    assert (snapshots["b"]["state"], snapshots["b"]["reason"]) == (
        "queued",
        "start_timeout",
    )
    for now, expected in [(2, 4), (4, 8), (8, 12)]:
        reopened = Store(cfg.database_path)
        Worker(cfg, reopened, runner).tick(now)
        row = reopened.get("ws", "a")
        assert row["reason"] == "start_timeout" and row["next_check"] == expected
    assert runner.submit.call_count == 1


def test_new_generation_preserves_initial_start_and_budget(config_env):
    cfg = Settings.from_env(config_env)
    store = Store(cfg.database_path)
    store.admit("ws", "a", {}, 0)
    row = store.reserve(1, 30)
    store.transition(row["rank"], state="running", started=2, run_id="old", checks=2)
    store.restore_generation(row["rank"], 3)
    fresh = Store(cfg.database_path).reserve(4, 30)
    assert (fresh["generation"], fresh["checks"], fresh["started"]) == (2, 2, 2)
    assert fresh["submission_key"] != row["submission_key"]


def test_restart_between_rows_keeps_lot_and_initial_start(config_env):
    import time
    from uuid import uuid4
    from enrich.run_data import collect_rows, progress
    from enrich.nodes.filter_emails import filter_rows
    from enrich.nodes.verify import verify_rows

    cfg = Settings.from_env(config_env)
    identifier = str(uuid4())
    work = cfg.work_dir / identifier
    work.mkdir(parents=True)
    store = Store(cfg.database_path)
    now = time.time()
    store.admit("ws", identifier, {}, now)
    row = store.reserve(now, 30)
    store.transition(
        row["rank"],
        state="running",
        run_id="interrupted",
        started=now,
        deadline=now + 60,
    )
    raw = [{"email": f"p{i}@example.test"} for i in range(2)]
    batch = collect_rows(work, cfg.archive_dir, identifier, "lot", raw)
    verify_rows(
        work,
        filter_rows(work, batch),
        lambda emails: [{"email": x, "result": "ok"} for x in emails],
    )
    progress(work, activeStage="importation", confirmedStage="qualite")
    runner = Mock()
    runner.observe.return_value = {"terminal": "failed"}
    Worker(cfg, store, runner).tick(now + 1)
    fresh = store.get("ws", identifier)
    assert (
        fresh["generation"] == 2
        and fresh["state"] == "queued"
        and fresh["started"] == now
    )
    assert (work / "leads.sqlite").is_file() and not store.outstanding(row["rank"])
