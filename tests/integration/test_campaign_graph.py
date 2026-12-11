import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest

from enrich.nodes import collect, filter_emails, verify
from enrich.run_data import archive_path


def test_dataset_to_importable_rows(tmp_path, monkeypatch):
    work = tmp_path / "run"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("APIFY_TOKEN", "fixture")
    monkeypatch.setenv("ENRICH_DATA_DIR", str(tmp_path))
    rows = [
        {"email": " Example@Test ", "linkedin": "first", "company_domain": "a.test"},
        {"email": "example@test", "linkedin": "second", "company_domain": "b.test"},
        {"email": "existing@test"},
        {"personal_email": "excluded@test"},
    ]
    answers = [
        {"email": email, "result": "ok"} for email in ("existing@test", "example@test")
    ]
    client = Mock()
    client.actor.return_value.call.side_effect = [
        SimpleNamespace(status="SUCCEEDED", default_dataset_id=id_)
        for id_ in ("raw", "verified")
    ]
    client.dataset.return_value.iterate_items.side_effect = [iter(rows), iter(answers)]
    monkeypatch.setattr(collect, "ApifyClient", lambda token: client)
    criteria = {"file_name": "test", "fetch_count": 100}
    (work / "criteria.json").write_text(json.dumps(criteria))
    campaign = str(uuid4())
    msg = {"campaign_id": campaign, "criteria_ref": "criteria.json"}
    collected = collect.collect(msg)
    filtered = filter_emails.filter_rows(work, collected)
    verified = verify.verify(dict(msg, previous=filtered))
    assert verified["counters"]["good_contacts"] == 3
    assert verified["counters"]["good_with_linkedin"] == 2
    assert verified["counters"]["missing_emails"] == 1
    assert (
        json.loads(archive_path(tmp_path / "campagne payloads", campaign).read_text())
        == rows
    )
    with sqlite3.connect(work / verified["artifacts"]["db"]) as db:
        assert [
            json.loads(row[0])
            for row in db.execute(
                "SELECT raw FROM leads WHERE category='ok' ORDER BY rank"
            )
        ] == rows[:3]
    assert [call.args[0] for call in client.actor.call_args_list] == [
        "code_crafter/leads-finder",
        "account56/email-verifier",
    ]
    assert (
        client.actor.return_value.call.call_args_list[0].kwargs["run_input"] == criteria
    )
    assert set(
        client.actor.return_value.call.call_args_list[1].kwargs["run_input"]["emails"]
    ) == {"example@test", "existing@test"}


@pytest.mark.parametrize("lost", [False, True])
def test_four_scripts_in_zeroshot(config_env, tmp_path, monkeypatch, lost):
    import shutil
    import socket
    import sys
    import threading
    import time
    from pathlib import Path

    import uvicorn

    from enrich.api import create_app
    from enrich.config import Settings
    from enrich.crm import email_key
    from enrich.storage import Store
    from enrich.worker import Worker
    from enrich.zeroshot import Zeroshot

    if not shutil.which("zeroshot"):
        pytest.skip("Zeroshot requis")
    root = Path(__file__).resolve().parents[2]
    profile = tmp_path / "profile"
    shutil.copytree(root / "graphs/recherche-par-secteur", profile)
    runtime_path = profile / "runtime.json"
    runtime = json.loads(runtime_path.read_text())
    dataset = tmp_path / "dataset.json"
    dataset.write_text(
        json.dumps(
            [
                {
                    "email": " First@test ",
                    "company_domain": " EXEMPLE.FR. ",
                    "linkedin": "first",
                },
                {
                    "email": "first@test",
                    "company_domain": "different.test",
                    "linkedin": "second",
                },
                {"email": "other@test", "company_domain": "exemple.fr"},
                {"email": "old@test", "company_domain": "unused.test"},
                {"email": "refused@test"},
            ]
        )
    )
    for stage, module in [("collecte", "collect"), ("qualite", "verify")]:
        runtime["nodes"][stage]["command"] = [
            sys.executable,
            str(root / "tests/fixtures/phase4_apify.py"),
            module,
            str(dataset),
        ]
    runtime_path.write_text(json.dumps(runtime))
    cfg = Settings.from_env(
        config_env | {"ENRICH_GRAPH_PATH": str(profile / "graph.json")}
    )
    store = Store(cfg.database_path)
    crm = Mock()
    crm.find.side_effect = lambda kind, p: (
        "old-person" if email_key(p) == "old@test" else None
    )
    crm.create.side_effect = lambda kind, uid, p: (
        "refused" if email_key(p) == "refused@test" else "created"
    )
    if lost:

        def lose_person_receipt(kind, uid, payload):
            if kind == "people":
                raise httpx.ReadTimeout("receipt lost")
            return "created"

        crm.create.side_effect = lose_person_receipt
        crm.confirm.side_effect = [False, True]
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    url = "http://127.0.0.1:" + str(sock.getsockname()[1])
    monkeypatch.setenv("ENRICH_INTERNAL_URL", url)
    server = uvicorn.Server(
        uvicorn.Config(create_app(cfg, store, crm), log_level="error")
    )
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [sock]}, daemon=True
    )
    thread.start()
    campaign = str(uuid4())
    store.admit(cfg.workspace_id, campaign, {}, time.time())
    worker = Worker(cfg, store, Zeroshot(cfg), crm)
    if lost:
        waiting = str(uuid4())
        store.admit(cfg.workspace_id, waiting, {}, time.time())
    restarted = False
    try:
        limit = time.monotonic() + 180
        while time.monotonic() < limit:
            worker.tick(time.time())
            row = store.get(cfg.workspace_id, campaign)
            if lost and crm.confirm.call_count == 1 and not restarted:
                assert row["state"] == "reconciling"
                assert store.get(cfg.workspace_id, waiting)["state"] == "queued"
                worker = Worker(cfg, Store(cfg.database_path), Zeroshot(cfg), crm)
                restarted = True
            if row["finished"]:
                break
            time.sleep(0.1)
        if lost:
            assert restarted and row["state"] == "failed"
            summary = json.loads(row["snapshot"])
            assert summary["failedStage"] == "importation"
            assert summary["createdPeople"] == [crm.create.call_args.args[1]]
            assert summary["counters"]["created_people"] == 1
            assert crm.create.call_count == 2
            dataset.write_text("[]")
            while (
                time.monotonic() < limit
                and not store.get(cfg.workspace_id, waiting)["finished"]
            ):
                worker.tick(time.time())
                time.sleep(0.1)
            assert store.get(cfg.workspace_id, waiting)["state"] == "succeeded"
            assert crm.create.call_count == 2
            worker.tick(time.time())
            assert archive_path(cfg.archive_dir, campaign).exists()
            return
        assert row["state"] == "partial", row["snapshot"]
        summary = json.loads(row["snapshot"])
        counters = summary["counters"]
        assert (
            counters["created_people"],
            counters["batch_duplicates"],
            counters["existing_contacts"],
            counters["import_refusals"],
            counters["created_with_linkedin"],
        ) == (2, 1, 1, 1, 1)
        assert counters["created_companies"] == 1
        people = [c.args[2] for c in crm.create.call_args_list if c.args[0] == "people"]
        assert people[0]["companyId"] == people[1]["companyId"]
        assert people[0]["linkedinLink"]["primaryLinkUrl"] == "first"
        assert len(summary["createdPeople"]) == 2
        worker.tick(time.time())
        assert not (cfg.work_dir / campaign).exists()
        assert archive_path(cfg.archive_dir, campaign).exists()
    finally:
        server.should_exit = True
        thread.join(5)


def test_real_import_node_replays_through_authenticated_api(config_env, tmp_path):
    import time

    from fastapi.testclient import TestClient

    from enrich.api import create_app
    from enrich.config import Settings
    from enrich.crm import email_key
    from enrich.nodes.import_contacts import import_rows
    from enrich.run_data import collect_rows
    from enrich.storage import Store

    campaign, following = str(uuid4()), str(uuid4())
    settings = Settings.from_env(config_env)
    store = Store(settings.database_path)
    for identifier in (campaign, following):
        store.admit(settings.workspace_id, identifier, {}, time.time())
    crm = Mock()
    crm.find.side_effect = lambda kind, payload: (
        "prior" if email_key(payload) == "existing@test" else None
    )
    crm.create.return_value = "created"
    api = TestClient(create_app(settings, store, crm))
    endpoint = f"/internal/campaigns/{campaign}/import"
    summary = {"summary": True}
    assert api.post(endpoint, json=summary).status_code == 403
    row = store.reserve(time.time(), 30)
    rank = row["rank"]
    token = (store.path.parent / "run-tokens" / str(rank)).read_text()
    headers = {"Authorization": "Bearer " + token}

    def post(body):
        return api.post(endpoint, json=body, headers=headers)

    assert post(summary).json() == {"code": "run_start_pending"}
    store.transition(rank, state="running", run_id="run", deadline=time.time() + 200)
    rows = [
        {"email": " X@test ", "linkedin": "first", "company_domain": "first.test"},
        {"email": "x@test", "linkedin": "second", "company_domain": "second.test"},
        {"email": "existing@test", "company_domain": "unused.test"},
    ]
    batch = collect_rows(tmp_path, tmp_path / "archive", campaign, "test", rows)
    filtered = filter_emails.filter_rows(tmp_path, batch)
    verified = verify.verify_rows(
        tmp_path,
        filtered,
        lambda emails: ({"email": e, "result": "ok"} for e in emails),
    )

    def request(body):
        response = post(body)
        response.raise_for_status()
        return response.json()

    first = import_rows(tmp_path, verified, request)
    assert import_rows(tmp_path, verified, request) == first
    counts = first["counters"]
    assert (
        counts["created_people"],
        counts["batch_duplicates"],
        counts["existing_contacts"],
        counts["created_with_linkedin"],
    ) == (1, 1, 1, 1)
    company, person = crm.create.call_args_list
    assert company.args[2]["domainName"]["primaryLinkUrl"] == "first.test"
    assert person.args[2]["linkedinLink"]["primaryLinkUrl"] == "first"
    assert person.args[2]["companyId"] == company.args[1]
    store.transition(rank, state="succeeded", token_hash=None, finished=time.time())
    second = store.reserve(time.time(), 20)
    store.transition(
        second["rank"], state="running", run_id="next", deadline=time.time() + 30
    )
    assert post(summary).status_code == 403
    assert (
        api.post(
            endpoint.replace(campaign, following), json=summary, headers=headers
        ).status_code
        == 403
    )
