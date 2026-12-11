import pytest

from enrich.storage import Store


def test_write_authority_is_bound_to_active_reservation(tmp_path):
    queue = Store(tmp_path / "queue.sqlite")
    for campaign in ("a", "b"):
        queue.admit("ws", campaign, {}, 1)
    rank = queue.reserve(2, 10)["rank"]
    token = (tmp_path / "run-tokens" / str(rank)).read_text()

    def engage(campaign, credential, key, now):
        return queue.begin_write("ws", campaign, credential, key, now)

    with pytest.raises(PermissionError):
        engage("a", "", "person", 3)
    with pytest.raises(BlockingIOError, match="run_start_pending"):
        engage("a", token, "person", 3)
    queue.transition(rank, state="running", run_id="run-a", started=4, deadline=20)
    assert engage("a", token, "person", 5)
    assert not engage("a", token, "person", 6)
    queue.transition(rank, state="reconciling")
    assert Store(tmp_path / "queue.sqlite").outstanding(rank)
    with pytest.raises(PermissionError):
        engage("a", token, "late", 7)
    queue.resolve_write(rank, "person")
    queue.transition(rank, state="failed", finished=8)
    second = queue.reserve(9, 10)
    assert second["campaign_id"] == "b"
    for campaign in ("a", "b"):
        with pytest.raises(PermissionError):
            engage(campaign, token, "late", 10)


@pytest.mark.parametrize("terminal", ["failed", "timeout"])
def test_lost_receipt_holds_fifo_after_restart(config_env, terminal):
    import json
    import time
    from unittest.mock import Mock

    import httpx

    from enrich.config import Settings
    from enrich.import_service import ImportService
    from enrich.worker import Worker

    cfg = Settings.from_env(config_env)
    store = Store(cfg.database_path)
    now = time.time()
    for campaign in ("a", "b"):
        store.admit("ws", campaign, {}, now)
    row = store.reserve(now, 10)
    rank = row["rank"]
    token = (store.path.parent / "run-tokens" / str(rank)).read_text()
    store.transition(
        rank, state="running", run_id="a-run", started=now, deadline=now + 10
    )
    crm = Mock()
    crm.find.return_value = None
    crm.create.side_effect = httpx.ReadTimeout("lost")
    crm.confirm.side_effect = [False, httpx.ConnectError("offline"), True]
    with pytest.raises(httpx.ReadTimeout):
        ImportService(store, crm).contact("ws", "a", token, {"email": "a@test"})
    runner = Mock()
    runner.observe.return_value = {"started": now, "terminal": "failed"}
    runner.stopped.return_value = True
    runner.submit.return_value = "b-run"
    start = now + (11 if terminal == "timeout" else 1)
    for t in (start, start + 1):
        Worker(cfg, Store(cfg.database_path), runner, crm).tick(t)
    assert store.get("ws", "a")["state"] == "reconciling"
    assert store.get("ws", "b")["state"] == "queued"
    for t in (start + 4, start + 10, start + 11):
        Worker(cfg, Store(cfg.database_path), runner, crm).tick(t)
    final = store.get("ws", "a")
    assert final["state"] == "failed"
    snapshot = json.loads(final["snapshot"])
    assert snapshot["failedStage"] == "importation"
    assert snapshot["createdPeople"] == [crm.create.call_args.args[1]]
    assert snapshot["counters"]["created_people"] == 1
    assert store.get("ws", "b")["run_id"] == "b-run"
    crm.create.assert_called_once()
    runner.submit.assert_called_once()


@pytest.mark.parametrize(
    "domain,uid,expected",
    [
        (" EXEMPLE.FR. ", None, 1),
        ("www.exemple.fr", None, 2),
        ("www.exemple.fr", "common", 1),
    ],
)
def test_replay_and_paginated_history(tmp_path, domain, uid, expected):
    import json
    import time
    from types import SimpleNamespace

    import httpx

    from enrich.crm import Twenty
    from enrich.import_service import ImportService

    store = Store(tmp_path / "queue")
    store.admit("ws", "campaign", {}, 1)
    rank = store.reserve(1, 30)["rank"]
    store.transition(rank, state="running", run_id="run", deadline=time.time() + 300)
    auth = ("ws", "campaign", (tmp_path / "run-tokens" / str(rank)).read_text())
    history = {
        "id": "untouched",
        "emails": {"primaryEmail": " OLD@TEST "},
        "companyId": "original",
        "jobTitle": "historical",
    }
    records = {"people": [{"id": "other"}, dict(history)], "companies": []}

    def handler(request):
        kind = request.url.path.strip("/")
        if request.method == "POST":
            record = json.loads(request.content)
            records[kind].append(record)
            singular = "Person" if kind == "people" else "Company"
            return httpx.Response(201, json={"data": {"create" + singular: record}})
        offset = int(request.url.params.get("starting_after", "0"))
        return httpx.Response(
            200,
            json={
                "data": {kind: records[kind][offset : offset + 1]},
                "pageInfo": {
                    "hasNextPage": len(records[kind]) > offset + 1,
                    "endCursor": str(offset + 1),
                },
            },
        )

    crm = Twenty(SimpleNamespace(twenty_url="http://test", twenty_api_key="fixture"))
    crm.client.close()
    crm.client = httpx.Client(
        base_url="http://test", transport=httpx.MockTransport(handler)
    )
    service = ImportService(store, crm)
    rows = [
        {
            "email": "new@test",
            "linkedin": "first",
            "company_domain": domain,
            "company_linkedin_uid": uid,
        },
        {
            "email": "new2@test",
            "company_domain": "exemple.fr",
            "company_linkedin_uid": uid,
        },
        {"email": "old@test", "company_domain": "avoid.test", "job_title": "changed"},
    ]
    for _ in range(2):
        assert [service.contact(*auth, row) for row in rows] == [
            "created",
            "created",
            "existing",
        ]
    assert len(records["companies"]) == expected
    assert len(records["people"]) == 4 and records["people"][1] == history
    assert store.totals(auth)["counters"] == dict(
        created_people=2,
        created_companies=expected,
        existing_contacts=1,
        import_refusals=0,
        created_with_linkedin=1,
    )


def test_late_response_after_revocation_and_closure(config_env):
    import time
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from unittest.mock import Mock

    from enrich.import_service import ImportService

    store = Store(config_env["ENRICH_DATA_DIR"] + "/queue")
    store.admit("ws", "a", {}, 0)
    rank = store.reserve(1, 30)["rank"]
    store.transition(rank, state="running", run_id="run", deadline=time.time() + 60)
    token = (store.path.parent / "run-tokens" / str(rank)).read_text()
    entered, release = Event(), Event()
    crm = Mock()
    crm.find.return_value = None

    def create(*args):
        entered.set()
        assert release.wait(10)
        return "created"

    crm.create.side_effect = create
    service = ImportService(store, crm)
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(service.contact, "ws", "a", token, {"email": "late@test"})
        try:
            assert entered.wait(10)
            store.transition(rank, state="reconciling", token_hash=None)
            with pytest.raises(PermissionError):
                store.totals(("ws", "a", token))
            (entry,) = store.uncertain(rank)
            crm.confirm.return_value = True
            assert service.reconcile(entry)
            store.transition(rank, state="failed", finished=time.time())
            frozen = store.get("ws", "a")
        finally:
            release.set()
        future.result()
    assert store.get("ws", "a") == frozen
    crm.create.assert_called_once()


def test_terminal_validation_refusal_is_final_but_empty_read_is_inconclusive():
    from types import SimpleNamespace

    import httpx

    from enrich.crm import Twenty

    crm = Twenty(SimpleNamespace(twenty_url="http://fixture", twenty_api_key="fixture"))
    crm.client.close()

    def reply(request):
        if request.method == "GET":
            return httpx.Response(404)
        return httpx.Response(
            400,
            json={
                "statusCode": 400,
                "error": "BadRequestException",
                "messages": ['Invalid UUID value for field "companyId"'],
            },
        )

    crm.client = httpx.Client(
        base_url="http://fixture", transport=httpx.MockTransport(reply)
    )
    assert crm.create("people", "id", {}) == "refused"
    assert not crm.confirm("people", "id", {})


def test_refusal_of_engaged_write_releases_waiting_campaign(config_env):
    import json
    import time
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from unittest.mock import Mock

    from enrich.config import Settings
    from enrich.import_service import ImportService
    from enrich.worker import Worker

    cfg = Settings.from_env(config_env)
    store = Store(cfg.database_path)
    for campaign in ("a", "b"):
        store.admit("ws", campaign, {}, time.time())
    rank = store.reserve(time.time(), 60)["rank"]
    store.transition(rank, state="running", run_id="run-a", deadline=time.time() + 100)
    token = (store.path.parent / "run-tokens" / str(rank)).read_text()
    crm, runner = Mock(), Mock()
    entered, release = Event(), Event()

    def delayed_refusal(*args):
        entered.set()
        assert release.wait(10)
        return "refused"

    crm.create.side_effect = delayed_refusal
    crm.find.return_value = None
    crm.confirm.return_value = False
    runner.stopped.return_value = True
    runner.submit.return_value = "run-b"
    runner.observe.return_value = {"started": time.time(), "terminal": "failed"}
    now = time.time()
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(
            ImportService(store, crm).contact, "ws", "a", token, {"email": "a@test"}
        )
        try:
            assert entered.wait(10)
            for seconds in (1, 2):
                Worker(cfg, Store(cfg.database_path), runner, crm).tick(now + seconds)
            assert store.get("ws", "a")["state"] == "reconciling"
            assert store.get("ws", "b")["state"] == "queued"
        finally:
            release.set()
        assert future.result() == "refused"
    for seconds in (5, 6):
        Worker(cfg, Store(cfg.database_path), runner, crm).tick(now + seconds)
    snapshot = json.loads(store.get("ws", "a")["snapshot"])
    assert snapshot["counters"]["import_refusals"] == 1
    assert (
        snapshot["counters"]["created_people"] == 0 and snapshot["createdPeople"] == []
    )
    assert store.get("ws", "a")["state"] == "failed"
    assert store.get("ws", "b")["run_id"] == "run-b"
    runner.submit.assert_called_once()


def test_optional_fields_and_structured_source_mapping():
    from enrich.crm import COMPANY_FIELDS, PERSON_FIELDS, map_record

    row = {key: key for key in set(PERSON_FIELDS) | set(COMPANY_FIELDS)}
    row.update(
        email=" X@TEST ",
        personal_email="extra@test",
        company_domain=" X.TEST. ",
        company_technologies=["A", "B"],
        keywords=["one", "two"],
        company_annual_revenue="298000",
        company_annual_revenue_clean="298K",
    )
    person = map_record(row, "people")
    company = map_record(row, "companies")
    assert person["sectorPersonSource"] == {key: row[key] for key in PERSON_FIELDS}
    assert company["sectorCompanySource"] == {key: row[key] for key in COMPANY_FIELDS}
    assert person["emails"] == {
        "primaryEmail": "x@test",
        "additionalEmails": ["extra@test"],
    }
    assert person["name"] == {"firstName": "first_name", "lastName": "last_name"}
    assert company["sectorLinkedinUid"] == row["company_linkedin_uid"]
    assert company["phones"] == {"primaryPhoneNumber": row["company_phone"]}
    assert map_record({"email": "x@test", "linkedin": "   "}, "people") == {
        "emails": {"primaryEmail": "x@test"},
        "sectorPersonSource": {"email": "x@test"},
    }
    assert map_record({}, "companies") == {"sectorCompanySource": {}}
