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
    assert store.totals(auth)["counters"] == {
        "created_people": 2,
        "created_companies": expected,
        "existing_contacts": 1,
        "import_refusals": 0,
        "created_with_linkedin": 1,
    }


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
    from enrich.crm import ValidationRefusal

    with pytest.raises(ValidationRefusal, match="companyId"):
        crm.create("people", "id", {})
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
        "apifyEmail": "x@test",
    }
    assert map_record({}, "companies") == {"sectorCompanySource": {}}


def test_ambiguous_company_on_later_page_stays_uncertain():
    from unittest.mock import Mock

    import httpx

    from enrich.crm import Twenty

    crm = object.__new__(Twenty)
    crm.client = Mock()
    crm.client.get.return_value = httpx.Response(404)
    company = {"domainName": {"primaryLinkUrl": "third.test"}}
    crm.records = lambda _: iter([dict(company, id="one"), dict(company, id="two")])
    assert crm.inspect_write("companies", "reserved", company)[0] == "uncertain"


def test_absence_retry_preserves_body_and_uuid(tmp_path):
    import time
    from unittest.mock import Mock
    from uuid import uuid4

    import httpx

    from enrich.import_service import ImportService
    from enrich.import_verification import verify_import
    from enrich.nodes.filter_emails import filter_rows
    from enrich.nodes.verify import verify_rows
    from enrich.run_data import collect_rows

    identifier = str(uuid4())
    raw = {"email": "one@example.test", "first_name": "Initial"}
    batch = collect_rows(tmp_path, tmp_path / "archives", identifier, "lot", [raw])
    verify_rows(
        tmp_path,
        filter_rows(tmp_path, batch),
        lambda emails: [{"email": emails[0], "result": "ok"}],
    )
    store = Store(tmp_path / "queue.sqlite")
    store.admit("ws", identifier, {}, 1)
    rank = store.reserve(2, 30)["rank"]
    store.transition(rank, state="running", run_id="run", deadline=time.time() + 120)
    auth = ("ws", identifier, (tmp_path / "run-tokens" / str(rank)).read_text())
    crm = Mock()
    crm.find.return_value = None
    crm.create.side_effect = [
        httpx.ConnectError("no connection"),
        httpx.ConnectTimeout("no connection on retry"),
        "created",
    ]
    crm.inspect_write.return_value = ("absent", None)
    importer = ImportService(store, crm)
    for _ in range(2):
        with pytest.raises(httpx.TransportError):
            importer.contact(*auth, raw)
        assert verify_import(store, crm, auth, tmp_path, 1)["decision"] == "recheck"
        store.transition(rank, next_check=0)
        assert verify_import(store, crm, auth, tmp_path, 1)["decision"] == "resume"
    assert importer.contact(*auth, raw | {"first_name": "Changed"}) == "created"
    assert (
        crm.create.call_args_list[0]
        == crm.create.call_args_list[1]
        == crm.create.call_args_list[2]
    )
    assert verify_import(store, crm, auth, tmp_path, 1)["decision"] == "close"


def test_historical_person_body_uses_confirmed_company_link(tmp_path):
    import json
    from uuid import uuid4

    from enrich.import_verification import historical_body
    from enrich.nodes.filter_emails import filter_rows
    from enrich.nodes.verify import verify_rows
    from enrich.run_data import collect_rows, work_db

    company = str(uuid4())
    raw = {
        "email": "old@example.test",
        "company_domain": "old.example.test",
        "first_name": "Ancien",
    }
    batch = collect_rows(tmp_path, tmp_path / "archive", str(uuid4()), "lot", [raw])
    batch = verify_rows(
        tmp_path,
        filter_rows(tmp_path, batch),
        lambda _: [{"email": raw["email"], "result": "ok"}],
    )
    store = Store(tmp_path / "queue")
    entry = {
        "rank": 1,
        "kind": "people",
        "operation": "email:" + raw["email"],
        "payload": json.dumps({"emails": {"primaryEmail": raw["email"]}}),
    }
    with store.transaction() as db, work_db(tmp_path, batch) as leads:
        assert historical_body(leads, db, entry) is None
        db.execute(
            "INSERT INTO writes(rank,operation,kind,crm_id,resolved,outcome) VALUES(1,'domain:old.example.test','companies',?,1,'created')",
            (company,),
        )
        rank, body = historical_body(leads, db, entry)
        assert (
            rank == 0
            and body["companyId"] == company
            and body["name"]["firstName"] == "Ancien"
        )


@pytest.mark.parametrize(
    "second,expected",
    [
        (None, ("existing", "manual")),
        (
            {
                "id": "other",
                "sectorLinkedinUid": "uid",
                "domainName": {"primaryLinkUrl": "other.test"},
            },
            ("uncertain", None),
        ),
    ],
)
def test_reconciliation_exhausts_paginated_domain_and_uid(second, expected):
    from types import SimpleNamespace

    import httpx

    from enrich.crm import Twenty

    candidate = {
        "sectorLinkedinUid": "uid",
        "domainName": {"primaryLinkUrl": "third.test"},
    }
    pages = []

    def serve(req):
        if req.url.path.endswith("/reserved"):
            return httpx.Response(404)
        cursor = req.url.params.get("starting_after")
        pages.append(cursor)
        records = (
            [dict(candidate, id="manual")]
            if cursor is None
            else ([second] if second else [])
        )
        return httpx.Response(
            200,
            json={
                "data": {"companies": records},
                "pageInfo": {
                    "hasNextPage": cursor is None,
                    "endCursor": "next" if cursor is None else None,
                },
            },
        )

    crm = Twenty(SimpleNamespace(twenty_api_key="fixture", twenty_url="http://test"))
    crm.client.close()
    with httpx.Client(
        base_url="http://test/", transport=httpx.MockTransport(serve)
    ) as client:
        crm.client = client
        assert crm.inspect_write("companies", "reserved", candidate) == expected
        assert pages == [None, "next"]


@pytest.mark.parametrize(
    "page",
    [
        {"data": {"companies": []}, "pageInfo": {}},
        {"data": {"companies": {}}, "pageInfo": {"hasNextPage": False}},
        {"data": {"companies": [{}]}, "pageInfo": {"hasNextPage": False}},
        {
            "data": {"companies": []},
            "pageInfo": {"hasNextPage": True, "endCursor": "loop"},
        },
    ],
)
def test_incomplete_page_is_not_an_absence(page):
    from types import SimpleNamespace

    import httpx

    from enrich.crm import Twenty

    def serve(request):
        if request.url.path.endswith("/reserved"):
            return httpx.Response(404)
        return httpx.Response(200, json=page)

    crm = Twenty(SimpleNamespace(twenty_api_key="test", twenty_url="http://test"))
    crm.client.close()
    with httpx.Client(
        base_url="http://test", transport=httpx.MockTransport(serve)
    ) as client:
        crm.client = client
        assert crm.inspect_write(
            "companies", "reserved", {"sectorLinkedinUid": "123"}
        ) == ("uncertain", None)


def test_manual_person_appears_after_retry_was_authorized(tmp_path):
    import time
    from unittest.mock import Mock

    from enrich.crm import map_record
    from enrich.import_service import ImportService

    store = Store(tmp_path / "queue")
    store.admit("ws", "campaign", {}, 1)
    rank = store.reserve(2, 30)["rank"]
    store.transition(rank, state="running", run_id="run", deadline=time.time() + 120)
    auth = ("ws", "campaign", (tmp_path / "run-tokens" / str(rank)).read_text())
    row = {"email": "manual@example.test"}
    payload = map_record(row, "people")
    key = "email:" + row["email"]
    entry, _ = store.engage(auth, key, "people", payload, body=payload, source_rank=2)
    with store.transaction() as db:
        db.execute(
            "UPDATE writes SET outcome='retry' WHERE rank=? AND operation=?",
            (rank, key),
        )
    crm = Mock()
    crm.find.return_value = "manual"
    crm.inspect_write.return_value = ("existing", "manual")
    assert ImportService(store, crm).contact(*auth, row, 2) == "existing"
    settled = store.entry(auth, key)
    assert (settled["crm_id"], settled["linked_id"]) == (entry["crm_id"], "manual")
    crm.create.assert_not_called()


def test_initial_crm_lookup_outage_is_bounded_and_resumes_before_company(tmp_path):
    import time
    from unittest.mock import Mock
    from uuid import uuid4

    import httpx

    from enrich.import_service import ImportService
    from enrich.import_verification import verify_import
    from enrich.nodes.filter_emails import filter_rows
    from enrich.nodes.verify import verify_rows
    from enrich.run_data import collect_rows
    from enrich.storage import token_name

    campaign = str(uuid4())
    row = {"email": "one@example.test", "company_domain": "one.test"}
    batch = collect_rows(tmp_path, tmp_path / "archive", campaign, "lot", [row])
    verify_rows(
        tmp_path,
        filter_rows(tmp_path, batch),
        lambda _: [{"email": row["email"], "result": "ok"}],
    )
    store = Store(tmp_path / "queue")
    store.admit("ws", campaign, {}, 1)
    crm = Mock()
    importer = ImportService(store, crm)

    def activate():
        reservation = store.reserve(time.time(), 30)
        store.transition(
            reservation["rank"],
            state="running",
            run_id="run",
            deadline=time.time() + 120,
        )
        return (
            "ws",
            campaign,
            (tmp_path / "run-tokens" / token_name(reservation)).read_text(),
        )

    auth = activate()
    crm.find.side_effect = crm.inspect_write.side_effect = httpx.ConnectError("offline")
    with pytest.raises(httpx.ConnectError):
        importer.contact(*auth, row, 0)
    for expected in ("recheck", "recheck", "suspend"):
        decision = verify_import(store, crm, auth, tmp_path, 0)
        assert (
            decision["decision"] == expected
            and decision["operation"] == "email:" + row["email"]
        )
    crm.create.assert_not_called()
    store.transition(1, state="suspended", token_hash=None)
    assert store.resume_import("ws", campaign, 1, tmp_path)[0] == 202
    auth = activate()
    crm.inspect_write.side_effect = crm.find.side_effect = None
    crm.inspect_write.return_value = ("absent", None)
    crm.find.return_value = None
    crm.create.return_value = "created"
    assert verify_import(store, crm, auth, tmp_path, 0)["decision"] == "resume"
    assert importer.contact(*auth, row, 0) == "created"
    company, person = crm.create.call_args_list
    assert person.args[2]["companyId"] == company.args[1]
    assert verify_import(store, crm, auth, tmp_path, 0)["decision"] == "close"


def test_historical_company_body_ignores_skipped_rows_and_checks_uid(tmp_path):
    import json
    from uuid import uuid4

    from enrich.import_verification import historical_body
    from enrich.nodes.filter_emails import filter_rows
    from enrich.nodes.verify import verify_rows
    from enrich.run_data import collect_rows, work_db

    rows = [
        {
            "email": "manual@test",
            "company_domain": "third.test",
            "company_name": "Manuelle",
        },
        {"email": "duplicate@test", "company_domain": "other.test"},
        {
            "email": "duplicate@test",
            "company_domain": "third.test",
            "company_name": "Doublon",
        },
        {
            "email": "third@test",
            "company_domain": "third.test",
            "company_name": "Source",
            "company_linkedin_uid": "123",
        },
    ]
    batch = collect_rows(tmp_path, tmp_path / "archive", str(uuid4()), "lot", rows)
    batch = verify_rows(
        tmp_path,
        filter_rows(tmp_path, batch),
        lambda emails: [{"email": e, "result": "ok"} for e in emails],
    )
    store = Store(tmp_path / "queue")
    identity = {
        "domainName": {"primaryLinkUrl": "third.test"},
        "sectorLinkedinUid": "123",
    }
    entry = {
        "rank": 1,
        "kind": "companies",
        "operation": "domain:third.test",
        "payload": json.dumps(identity),
    }
    with store.transaction() as db, work_db(tmp_path, batch) as leads:
        db.execute(
            "INSERT INTO writes(rank,operation,kind,resolved,outcome) VALUES(1,'email:manual@test','people',1,'existing')"
        )
        rank, body = historical_body(leads, db, entry)
        assert rank == 3 and body["name"] == "Source"
        inconsistent = json.dumps(identity | {"sectorLinkedinUid": "456"})
        assert historical_body(leads, db, entry | {"payload": inconsistent}) is None
