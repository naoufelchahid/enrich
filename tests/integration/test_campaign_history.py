import json
from uuid import uuid4
from unittest.mock import Mock

import pytest

from enrich.config import Settings
from enrich.run_data import collect_rows
from enrich.storage import Store
from enrich.worker import Worker


@pytest.mark.parametrize(
    "state,rows", [("succeeded", 10), ("succeeded", 0), ("partial", 10), ("failed", 10)]
)
def test_worker_projects_history_after_purge_and_restart(
    config_env, tmp_path, state, rows
):
    settings = Settings.from_env(config_env)
    campaign = str(uuid4())
    ws = settings.workspace_id
    queue = Store(settings.database_path)
    queue.admit(ws, campaign, {"file_name": "Recette"}, 1)
    rank = queue.reserve(2, 20)["rank"]
    result = collect_rows(
        tmp_path, settings.archive_dir, campaign, "Recette", [{}] * rows
    )
    people = [str(uuid4())] if rows else []
    counters = {
        "rows": rows,
        "submitted": 8 if rows else 0,
        "good_contacts": 4 if rows else 0,
        "good_with_linkedin": 3 if rows else 0,
    }
    crm = Mock()
    queue.transition(
        rank,
        state="running",
        run_id="run",
        started=3,
        deadline=120,
        snapshot={"counters": counters},
    )
    queue.publish(crm)
    assert crm.project.call_args.args[2]["state"] == "running"
    queue.transition(
        rank, state=state, finished=100, snapshot={"createdPeople": people}
    )
    for now, retention in (
        (result["expires_at"] - 1, "Conservée"),
        (result["expires_at"], "Purgée"),
    ):
        reopened = Store(queue.path)
        Worker(settings, reopened, Mock()).tick(now)
        reopened.publish(crm)
        snapshot = crm.project.call_args.args[2]
        assert (
            snapshot["retention"] == retention
            and snapshot["archived_at"] == result["archived_at"]
        )
        assert (snapshot["state"], snapshot["createdPeople"], snapshot["counters"]) == (
            state,
            people,
            counters,
        )
        assert (
            json.loads(reopened.get(ws, campaign)["criteria"])["file_name"] == "Recette"
        )


def test_history_reconciliation_and_waiting_campaign_survive_restart(config_env):
    settings = Settings.from_env(config_env)
    ws = settings.workspace_id
    queue = Store(settings.database_path)
    a, b = str(uuid4()), str(uuid4())
    for campaign in (a, b):
        queue.admit(ws, campaign, {}, 1)
    rank = queue.reserve(2, 60)["rank"]
    queue.transition(rank, state="running", started=2, run_id="a", deadline=100)
    queue.transition(
        rank,
        state="reconciling",
        reason="interrupted",
        token_hash=None,
        snapshot={"failedStage": "importation", "counters": {"rows": 10}},
    )
    reopened = Store(queue.path)
    crm = Mock()
    for _ in (a, b):
        reopened.publish(crm)
    records = {call.args[1]: call.args[2] for call in crm.project.call_args_list}
    assert (records[a]["state"], records[a]["failedStage"], records[a]["counters"]) == (
        "reconciling",
        "importation",
        {"rows": 10},
    )
    assert (records[b]["state"], records[b]["reason"]) == ("queued", "interrupted")
