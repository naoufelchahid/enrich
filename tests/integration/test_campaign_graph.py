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


def worker_process(settings, channel):
    from enrich.storage import Store
    from enrich.worker import Worker
    from enrich.zeroshot import Zeroshot

    worker = Worker(settings, Store(settings.database_path), Zeroshot(settings))
    while (now := channel.recv()) is not None:
        worker.tick(now)
        channel.send(True)


@pytest.mark.parametrize("lost", [False, "late", "restart"])
def test_sector_graph_in_zeroshot(config_env, tmp_path, monkeypatch, lost):
    import os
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
    config_file = (
        os.environ.get("ENRICH_TEST_TWENTY_CONFIG") if lost == "restart" else None
    )
    live = json.loads(Path(config_file).read_text()) if config_file else None
    if live:
        config_env.update(
            ENRICH_WORKSPACE_ID=live["ws"],
            ENRICH_ACCOUNT_ID=live["member"],
            TWENTY_API_URL=live["base"],
            TWENTY_API_KEY=live["token"],
            ENRICH_SERVICE_SECRET=live["secret"],
        )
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
    events = []
    companies, people = {}, {}

    def log(event, **values):
        events.append(dict(time=time.time(), event=event, **values))

    from enrich import import_verification

    decide = import_verification.verify_import

    def record_decision(*args):
        result = decide(*args)
        log("verification", **result)
        return result

    monkeypatch.setattr(import_verification, "verify_import", record_decision)

    domain = f"{uuid4().hex[:12]}.example.test" if live else "example.test"
    if lost:
        dataset.write_text(
            json.dumps(
                [
                    {
                        "email": f"person{i}@{domain}",
                        "company_domain": f"company{i}.{domain}",
                    }
                    for i in range(1, 5)
                ]
            )
        )
        crm.find.return_value = None
        crm.find.side_effect = None

        def create(kind, uid, payload):
            if live:
                assert actual_crm.create(kind, uid, payload) == "created"
            records = companies if kind == "companies" else people
            records[uid] = payload
            log(
                "create",
                kind=kind,
                id=uid,
                email=email_key(payload),
                companyId=payload.get("companyId"),
                domain=payload.get("domainName"),
            )
            if kind == "companies" and len(companies) == 3:
                raise httpx.ReadTimeout("receipt lost")
            return "created"

        def inspect(kind, uid, payload):
            cycle = crm.inspect_write.call_count
            visible = cycle >= (3 if lost == "late" else 4)
            log("read", id=uid, visible=visible, cycle=cycle)
            if live and visible:
                return actual_crm.inspect_write(kind, uid, payload)
            return ("created", uid) if visible else ("uncertain", None)

        crm.create.side_effect = create
        crm.inspect_write.side_effect = inspect
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((live["host"], live["port"]) if live else ("127.0.0.1", 0))
    host, port = sock.getsockname()
    url = f"http://{host}:{port}"
    monkeypatch.setenv("ENRICH_INTERNAL_URL", url)
    server = uvicorn.Server(
        uvicorn.Config(create_app(cfg, store, crm), log_level="error")
    )
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [sock]}, daemon=True
    )
    thread.start()
    campaign = str(uuid4())
    if live:
        from enrich.crm import Twenty

        actual_crm = Twenty(cfg)
        crm.verify.side_effect = actual_crm.verify
        crm.find.side_effect = actual_crm.find
        record = {
            "id": campaign,
            "name": "Recette SC-001",
            "authorizedAccount": cfg.account_id,
            "criteria": {"fetch_count": 4, "file_name": "Recette SC-001"},
        }
        actual_crm.client.post("sectorCampaigns", json=record).raise_for_status()
    store.admit(cfg.workspace_id, campaign, {}, time.time())
    worker = Worker(cfg, store, Zeroshot(cfg), crm)
    runner = worker.runner
    import multiprocessing

    ctx = multiprocessing.get_context("spawn")

    def start_worker():
        parent, child = ctx.Pipe()
        process = ctx.Process(target=worker_process, args=(cfg, child), daemon=True)
        process.start()
        child.close()
        log("worker_started", pid=process.pid)
        return process, parent

    process, channel = start_worker() if lost == "restart" else (None, None)
    runs = {}
    restarted = False
    resumed = False
    before = None
    try:
        limit = time.monotonic() + 220
        while time.monotonic() < limit:
            if process:
                channel.send(time.time())
                assert channel.poll(60)
                assert channel.recv()
            else:
                worker.tick(time.time())
            row = store.get(cfg.workspace_id, campaign)
            if row["run_id"]:
                runs[row["generation"]] = row["run_id"]
            if lost and not before and row["checks"] == 1:
                before = (
                    (cfg.work_dir / campaign / "actors.jsonl").read_text().splitlines()
                )
            if lost == "restart" and row["checks"] == 2 and not restarted:
                log(
                    "before_stop",
                    checks=row["checks"],
                    generation=row["generation"],
                    run=row["run_id"],
                )
                runner.stop(row["run_id"])
                assert runner.stopped(row["run_id"])
                old_token = (
                    store.path.parent / "run-tokens" / str(row["rank"])
                ).read_text()
                channel.send(None)
                process.join(10)
                assert process.exitcode == 0
                channel.close()
                process, channel = start_worker()
                restarted = True
            if row["state"] == "suspended" and not resumed:
                assert restarted and row["checks"] == 3
                log(
                    "suspended",
                    generation=row["generation"],
                    detail=json.loads(row["snapshot"])["recovery"],
                )
                with httpx.Client(base_url=url) as client:
                    stale = client.post(
                        f"/internal/campaigns/{campaign}/import",
                        json={"summary": True},
                        headers={"Authorization": "Bearer " + old_token},
                    )
                    assert stale.status_code == 403
                    log("revoked_token", status=stale.status_code)
                    if live:
                        store.publish(actual_crm)
                        # Le seul dossier en attente de publication est celui de cet essai.
                        projection = actual_crm.client.get(
                            f"sectorCampaigns/{campaign}"
                        ).json()["data"]["sectorCampaign"]
                        assert projection["campaignState"] == "suspended"
                        import subprocess

                        receipt = tmp_path / "twenty-resume.json"
                        component = subprocess.run(
                            [
                                "npm",
                                "test",
                                "--",
                                "tests/record.test.tsx",
                                "-t",
                                "SC-001 déclenche",
                            ],
                            cwd=root / "apps/twenty",
                            env=os.environ | {
                                "ENRICH_TEST_TWENTY_CAMPAIGN": campaign,
                                "ENRICH_TEST_TWENTY_RECEIPT": str(receipt),
                            },
                            check=False,
                            capture_output=True,
                            text=True,
                            timeout=100,
                        )
                        assert component.returncode == 0, (
                            component.stdout + component.stderr
                        )
                        assert receipt.exists(), component.stdout + component.stderr
                        log(
                            "resume_twenty_component",
                            activations=2,
                            requests=1,
                            status=202,
                            **json.loads(receipt.read_text()),
                        )
                    for expected in (200,) if live else (202, 200):
                        if live:
                            reply = httpx.post(
                                live["base"] + "/s/recherche-par-secteur/reprendre",
                                headers={"Authorization": "Bearer " + live["token"]},
                                json={
                                    "campaign_id": campaign,
                                    "generation": row["generation"],
                                },
                                timeout=60,
                            )
                        else:
                            reply = client.post(
                                f"/v1/campaigns/{campaign}/resume-import",
                                json={
                                    "workspace_id": cfg.workspace_id,
                                    "generation": row["generation"],
                                },
                                headers={
                                    "Authorization": "Bearer " + cfg.service_secret
                                },
                            )
                        assert reply.status_code == expected, reply.text
                        log(
                            "resume_twenty" if live else "resume_api",
                            status=expected,
                            **reply.json(),
                        )
                resumed = True
            if row["finished"]:
                break
            time.sleep(0.05)
        if lost:
            assert row["state"] == "succeeded", row
            assert restarted == resumed == (lost == "restart")
            assert len(runs) == (3 if restarted else 1)
            assert crm.create.call_count == 8
            assert len(people) == len(companies) == 4
            third, fourth = list(people.values())[2:]
            assert third["companyId"] == list(companies)[2]
            assert email_key(fourth) == f"person4@{domain}"
            after = (cfg.work_dir / campaign / "actors.jsonl").read_text().splitlines()
            assert before == after and len(after) == 2
            snapshot = json.loads(row["snapshot"])
            assert (
                snapshot["counters"]["created_people"]
                == snapshot["counters"]["created_companies"]
                == 4
            )
            if live:
                store.publish(actual_crm)
                projected = actual_crm.client.get(f"sectorCampaigns/{campaign}").json()[
                    "data"
                ]["sectorCampaign"]
                assert projected["campaignState"] == "succeeded"
                assert projected["createdPeople"] == snapshot["createdPeople"]
                # Le workflow standard de Twenty peut modifier une relation après le POST.
                for delay in (0, 90):
                    time.sleep(delay)
                    links = {}
                    for identity, payload in people.items():
                        person = actual_crm.client.get("people/" + identity).json()["data"][
                            "person"
                        ]
                        assert person["companyId"] == payload["companyId"]
                        assert (
                            actual_crm.client.get(
                                "companies/" + person["companyId"]
                            ).status_code
                            == 200
                        )
                        links[identity] = person["companyId"]
                    log("twenty_links_reread", delay=delay, links=links)
                log(
                    "twenty_closed",
                    state=projected["campaignState"],
                    createdPeople=projected["createdPeople"],
                )
            import subprocess

            sequences = {}
            for generation, run in runs.items():
                watch = subprocess.run(
                    ["zeroshot", "watch", run], check=False, capture_output=True, text=True
                )
                assert watch.returncode == (1 if restarted and generation == 1 else 0)
                stream = watch.stdout
                active = [
                    x
                    for line in stream.splitlines()
                    for x in json.loads(line)["status"].get("activeExecutions", [])
                ]
                nodes = [
                    x["nodeName"] if "nodeName" in x else x["node"] for x in active
                ]
                if generation > 1:
                    assert nodes[0] == "verification_import"
                    assert not set(nodes).intersection(
                        {"collecte", "normalisation", "qualite"}
                    )
                if lost == "late":
                    assert nodes == [
                        "collecte",
                        "normalisation",
                        "qualite",
                        "importation",
                        "verification_import",
                        "verification_import",
                        "verification_import",
                        "importation",
                        "verification_import",
                    ]
                sequences[generation] = active
            out = os.environ.get("ENRICH_TEST_EVIDENCE")
            if out:
                (Path(out) / f"{lost}.json").write_text(
                    json.dumps(
                        {
                            "campaign": campaign,
                            "runs": runs,
                            "executions": sequences,
                            "events": events,
                            "actorsBefore": before,
                            "actorsAfter": after,
                            "finalCounters": snapshot["counters"],
                            "createdPeople": list(people),
                        },
                        indent=2,
                    )
                    + "\n"
                )
            worker.tick(time.time())
            assert not (cfg.work_dir / campaign).exists()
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
        if process:
            if process.is_alive():
                channel.send(None)
                process.join(10)
            channel.close()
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


@pytest.mark.parametrize(
    "incident",
    ["late", "absent", "alternate", "conflict", "refusal", "offline", "manual"],
)
def test_interrupted_batch_replays_in_source_order(tmp_path, incident):
    """Un journal et un lot distincts par panne, mêmes chemins que les scripts du graphe."""
    import time

    from enrich.crm import email_key
    from enrich.import_service import ImportService, Unconfirmed
    from enrich.import_verification import verify_import
    from enrich.nodes.import_contacts import import_rows
    from enrich.run_data import collect_rows
    from enrich.storage import Store, token_name

    campaign = str(uuid4())
    raw = [
        {"email": f"p{i}@example.test", "company_domain": f"c{i}.test"}
        for i in range(4)
    ]
    batch = collect_rows(tmp_path, tmp_path / "archive", campaign, "electrical", raw)
    qualified = verify.verify_rows(
        tmp_path,
        filter_emails.filter_rows(tmp_path, batch),
        lambda emails: [{"email": email, "result": "ok"} for email in emails],
    )
    store = Store(tmp_path / "queue")
    store.admit("w", campaign, {}, 1)
    rank = store.reserve(2, 30)["rank"]
    store.transition(rank, state="running", run_id="run", deadline=time.time() + 120)
    auth = ("w", campaign, (tmp_path / "run-tokens" / str(rank)).read_text())
    crm = Mock()
    crm.find.return_value = None
    records = {"companies": {}, "people": {}}
    attempts = []
    manual = str(uuid4())

    def create(kind, uid, payload):
        if kind == "companies" and payload["domainName"]["primaryLinkUrl"] == "c2.test":
            attempts.append((uid, payload))
            if incident == "refusal":
                return "refused"
            if incident == "absent" and len(attempts) < 3:
                raise httpx.ConnectError("POST non transmis")
            if incident != "absent":
                records[kind][
                    manual if incident in ("alternate", "conflict") else uid
                ] = payload
                raise httpx.ReadTimeout("confirmation perdue")
        assert uid not in records[kind]
        records[kind][uid] = payload
        return "created"

    crm.create.side_effect = create

    def request(body):
        if body.get("summary"):
            return store.totals(auth)
        return ImportService(store, crm).contact(
            *auth, body["row"], body["source_rank"]
        )

    def check(expected):
        store.transition(rank, next_check=0)
        result = verify_import(store, crm, auth, tmp_path, 1)
        assert result["decision"] == expected
        return result

    if incident != "refusal":
        with pytest.raises(httpx.TransportError):
            import_rows(tmp_path, qualified, request)
        assert len(records["people"]) == 2
        if incident == "manual":
            store = Store(store.path)
            crm.find.side_effect = lambda kind, p: (
                manual if kind == "people" and email_key(p) == raw[2]["email"] else None
            )
        if incident == "absent":
            crm.inspect_write.return_value = "absent", None
            for i in range(2):
                check("recheck")
                check("resume")
                if i == 0:
                    with pytest.raises(httpx.ConnectError):
                        import_rows(tmp_path, qualified, request)
        else:
            crm.inspect_write.return_value = "uncertain", None
            if incident == "offline":
                crm.inspect_write.side_effect = httpx.ConnectError("offline")
            writes_before = crm.create.call_count
            for i in (1, 2):
                result = check("recheck")
                assert result["checks"] == i and result["remaining"] == 2
                with pytest.raises(Unconfirmed):
                    request({"row": raw[3], "source_rank": 3})
            assert crm.create.call_count == writes_before
            if incident in ("offline", "conflict"):
                result = check("suspend")
                assert result["checks"] == 3 and result["remaining"] == 2
                assert result["operation"] == "domain:c2.test" and result["reason"]
                # Deux épisodes admis après suspension, sans réimporter les deux premiers contacts.
                for generation in (1, 2):
                    store.transition(rank, state="suspended", token_hash=None)
                    assert (
                        store.resume_import("w", campaign, generation, tmp_path)[0]
                        == 202
                    )
                    assert (
                        store.resume_import("w", campaign, generation, tmp_path)[0]
                        == 200
                    )
                    reservation = store.reserve(time.time(), 30)
                    store.transition(
                        rank,
                        state="running",
                        run_id=f"run-{generation + 1}",
                        deadline=time.time() + 120,
                    )
                    old_auth = auth
                    auth = (
                        "w",
                        campaign,
                        (tmp_path / "run-tokens" / token_name(reservation)).read_text(),
                    )
                    with pytest.raises(PermissionError):
                        store.totals(old_auth)
                    if generation == 1:
                        for decision in ("recheck", "recheck", "suspend"):
                            check(decision)
                    assert crm.create.call_count == writes_before
                crm.inspect_write.side_effect = None
            crm.inspect_write.return_value = (
                ("existing", manual)
                if incident in ("alternate", "conflict")
                else ("created", attempts[0][0])
            )
            check("resume")

    first = import_rows(tmp_path, qualified, request)
    result = check("close")
    assert result["remaining"] == 0
    calls = crm.create.call_count
    for _ in range(2):
        assert import_rows(tmp_path, qualified, request) == first
        check("close")
    assert crm.create.call_count == calls
    assert len(records["people"]) == (3 if incident in ("manual", "refusal") else 4)
    assert email_key(list(records["people"].values())[-1]) == raw[3]["email"]
    if incident == "absent":
        assert attempts == [attempts[0]] * 3
    if incident == "refusal":
        assert [(r["source_rank"], r["operation"]) for r in result["refusals"]] == [
            (2, "domain:c2.test"),
            (2, "email:p2@example.test"),
        ]
        assert all(r["reason"] for r in result["refusals"])
    elif incident == "manual":
        assert result["counters"]["existing_contacts"] == 1
    else:
        third = list(records["people"].values())[2]
        assert third["companyId"] == (
            manual if incident in ("alternate", "conflict") else attempts[0][0]
        )
