import pytest

from enrich.backfill import backfill
from enrich.crm import map_record


def test_mapping_distinguishes_people_and_companies():
    row = dict(
        email="A@example.org",
        city="Rabat",
        company_city="Fès",
        industry="Énergie",
        company_size="11-50",
        state="",
    )
    person = map_record(row, "people", "origin")
    company = map_record(row, "companies", "origin")
    assert person["city"] == "Rabat"
    assert company["address"]["addressCity"] == "Fès"
    assert company["activitySector"] == "Énergie"
    assert company["sectorCompanySize"] == "11-50"
    assert person["sectorOriginId"] == company["sectorOriginId"] == "origin"
    assert "state" not in person["sectorPersonSource"]


@pytest.mark.parametrize("concurrent", [True, False])
def test_apply_only_previewed_values_and_replay(concurrent):
    record = {"sectorPersonSource": {"city": "Casablanca"}}

    def write(field, value, previous):
        if concurrent:
            record["city"] = "Rabat"
        if record.get(field) != previous:
            return False
        record[field] = value
        return True

    preview = backfill("people", record.copy(), [], write=write)
    assert preview["fields"]["city"]["value"] == "Casablanca"
    displayed = {"city": "Casablanca"}
    result = backfill("people", record.copy(), [], displayed, write)
    assert result["modified"] == int(not concurrent)
    assert result["fields"]["city"]["status"] == (
        "ignoré — renseigné entre-temps" if concurrent else "appliqué"
    )
    assert record["city"] == ("Rabat" if concurrent else "Casablanca")
    assert backfill("people", record.copy(), [], displayed, write)["modified"] == 0


def test_no_condition_or_origin_proof():
    record = {
        "sectorCompanySource": {"industry": "Énergie"},
        "sectorCompanySize": "manuel",
    }
    result = backfill("companies", record, [], {"activitySector": "Énergie"})
    assert result["modified"] == 0
    assert result["fields"]["activitySector"]["status"] == "prévisualisation seule"
    assert result["fields"]["sectorOriginId"]["status"] == "origine indéterminable"
    assert record["sectorCompanySize"] == "manuel"


@pytest.mark.parametrize(
    ("kind", "field", "key"),
    [("people", "city", "city"), ("companies", "activitySector", "industry")],
)
def test_record_route_checks_access_and_scopes_writes(config_env, kind, field, key):
    import base64
    import json
    from types import SimpleNamespace
    from uuid import uuid4

    import httpx
    from fastapi.testclient import TestClient

    from enrich.api import create_app
    from enrich.backfill import SOURCE
    from enrich.config import Settings
    from enrich.storage import Store

    record_id, witness = str(uuid4()), str(uuid4())
    rows = {
        i: {"id": i, field: None, SOURCE[kind]: {key: "cible"}}
        for i in (record_id, witness)
    }
    patch_count = 0
    version = "v2.26.0"

    def request(req):
        nonlocal patch_count
        if req.headers["authorization"] != "Bearer " + token:
            return httpx.Response(403)
        if req.url.path == "/client-config":
            return httpx.Response(200, json={"appVersion": version})
        if req.method == "GET":
            return httpx.Response(
                200,
                json={
                    "data": {
                        "person" if kind == "people" else "company": rows[
                            req.url.path.split("/")[-1]
                        ]
                    }
                },
            )
        assert req.method == "POST" and req.url.path == "/graphql"
        variables = json.loads(req.content)["variables"]
        assert variables["filter"] == {
            "and": [{"id": {"eq": record_id}}, {field: {"is": "NULL"}}]
        }
        rows[record_id].update(variables["data"])
        patch_count += 1
        return httpx.Response(
            200,
            json={
                "data": {
                    "updatePeople" if kind == "people" else "updateCompanies": [
                        {"id": record_id}
                    ]
                }
            },
        )

    cfg = Settings.from_env(config_env)
    token = (
        "fixture."
        + base64.urlsafe_b64encode(
            json.dumps(
                {"workspaceId": cfg.workspace_id, "userWorkspaceId": cfg.account_id}
            ).encode()
        ).decode()
        + ".fixture"
    )
    store = Store(cfg.database_path)
    with httpx.Client(
        base_url="http://core/rest/", transport=httpx.MockTransport(request)
    ) as core:
        api = TestClient(create_app(cfg, store, SimpleNamespace(client=core)))
        path = f"/v1/records/{kind}/{record_id}/backfill"
        body = {"workspace_id": cfg.workspace_id, "account_id": cfg.account_id}
        headers = {
            "Authorization": "Bearer " + cfg.service_secret,
            "X-Twenty-Token": token,
        }
        assert api.post(path, json=body).status_code == 401
        assert (
            api.post(
                path, headers=headers, json=body | {"workspace_id": "autre"}
            ).status_code
            == 403
        )
        assert (
            api.post(path, headers=headers, json=body).json()["fields"][field]["value"]
            == "cible"
        )
        assert patch_count == 0
        displayed = body | {"displayed": {field: "cible"}}
        assert (
            api.post(
                path, headers=headers | {"X-Twenty-Token": "interdit"}, json=displayed
            ).status_code
            == 403
        )
        assert api.post(path, headers=headers, json=displayed).json()["modified"] == 1
        assert api.post(path, headers=headers, json=displayed).json()["modified"] == 0
        assert patch_count == 1
        assert rows[witness][field] is None
        version = "unverified"
        rows[record_id][field] = None
        fallback = api.post(path, headers=headers, json=displayed).json()
        assert fallback["fields"][field]["status"] == "prévisualisation seule"
        assert not fallback["canApply"] and patch_count == 1


def test_shared_company_keeps_creation_campaign(tmp_path):
    import time
    from unittest.mock import Mock

    from enrich.import_service import ImportService
    from enrich.storage import Store

    records = {"people": {}, "companies": {}}
    crm = Mock()

    def create(kind, identity, payload):
        records[kind][identity] = payload.copy()
        return "created"

    crm.create.side_effect = create
    crm.find.side_effect = lambda kind, payload: (
        next(iter(records[kind]), None) if kind == "companies" else None
    )
    store = Store(tmp_path / "queue")
    for campaign in ("first", "second"):
        store.admit("ws", campaign, {}, time.time())
        rank = store.reserve(time.time(), 60)["rank"]
        store.transition(
            rank, state="running", run_id=campaign, deadline=time.time() + 600
        )
        token = (tmp_path / "run-tokens" / str(rank)).read_text()
        outcome = ImportService(store, crm).contact(
            "ws",
            campaign,
            token,
            {
                "email": campaign + "@example.org",
                "company_domain": "example.org",
                "industry": campaign,
            },
        )
        assert outcome == "created"
        store.transition(rank, state="succeeded", finished=time.time())
    [(company_id, company)] = records["companies"].items()
    assert company["sectorOriginId"] == company["activitySector"] == "first"
    assert [r["sectorOriginId"] for r in records["people"].values()] == [
        "first",
        "second",
    ]
    assert all(r["companyId"] == company_id for r in records["people"].values())


def test_older_journal_uses_only_matching_archived_sources(tmp_path):
    import json
    from types import SimpleNamespace
    from enrich.backfill import evidence
    from enrich.storage import Store

    store = Store(tmp_path / "queue")
    settings = SimpleNamespace(
        work_dir=tmp_path / "work", archive_dir=tmp_path / "archives"
    )
    path = settings.archive_dir / "campaign"
    path.mkdir(parents=True)
    (path / "raw.json").write_text(
        json.dumps(
            [
                {"email": "a@test", "city": "Casablanca"},
                {"email": "autre@test", "city": "Rabat"},
            ]
        )
    )
    store.admit("ws", "campaign", {}, 1)
    with store.transaction() as db:
        db.execute("""INSERT INTO writes(rank,operation,kind,resolved,outcome,crm_id)
            VALUES(1,'email:a@test','people',1,'existing','manual')""")
    rows = evidence(store, settings, "ws", "people", "manual")
    result = backfill("people", {}, rows)
    assert result["fields"]["city"]["value"] == "Casablanca"
    assert result["fields"]["sectorOriginId"]["status"] == "origine indéterminable"
    assert evidence(store, settings, "other", "people", "manual") == []
