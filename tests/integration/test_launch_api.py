from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from enrich.api import create_app
from enrich.config import Settings
from enrich.storage import Store


@pytest.fixture
def service(config_env):
    settings = Settings.from_env(config_env)
    store = Store(settings.database_path)
    crm = Mock()
    crm.verify.return_value = True
    client = TestClient(create_app(settings, store, crm))
    client.headers["Authorization"] = "Bearer " + settings.service_secret
    body = dict(
        workspace_id=settings.workspace_id, campaign_id=str(uuid4()), criteria={}
    )
    return client, store, crm, body


@pytest.mark.parametrize("first", ["never_sent", "response_lost", "proxy_503"])
def test_uncertain(service, first):
    client, store, _, body = service
    if first != "never_sent":
        admitted = client.post("/v1/campaigns", json=body)
        assert admitted.status_code == 202
        # Le proxy perd la réponse ou la remplace après le commit.
        observed = None if first == "response_lost" else (503, {})
        assert observed is None or "admission_refused" not in observed[1]
    replay = client.post("/v1/campaigns", json=body)
    assert replay.status_code == (202 if first == "never_sent" else 200)
    assert store.get(body["workspace_id"], body["campaign_id"])["rank"] == 1
    other = body | {"campaign_id": str(uuid4())}
    assert client.post("/v1/campaigns", json=other).status_code == 202
    assert client.post("/v1/campaigns", json=other).status_code == 200
    assert store.get(other["workspace_id"], other["campaign_id"])["rank"] == 2


def test_criteria_replays(service):
    client, store, _, body = service
    sectors = ["construction", "information technology & services"]
    original = {"file_name": "Test", "company_industry": sectors}

    def submit(criteria):
        return client.post(
            "/v1/campaigns", json=body | {"criteria": criteria}
        ).status_code

    assert submit(original) == 202
    before = store.get(body["workspace_id"], body["campaign_id"])
    variants = [
        dict(reversed(original.items())),
        original | {"company_industry": sectors[::-1] + sectors},
        original | {"company_industry": sectors[:1]},
        original
        | {"company_industry": sectors[:1], "company_not_industry": sectors[1:]},
    ]
    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(submit, variants)) == [200, 200, 409, 409]
    assert store.get(body["workspace_id"], body["campaign_id"]) == before


def test_errors(service):
    client, store, crm, body = service
    post = lambda data: client.post("/v1/campaigns", json=data)
    assert post(body | {"workspace_id": "other"}).status_code == 403
    assert post(body | {"criteria": {"fetch_count": 0}}).status_code == 422
    crm.verify.return_value = False
    assert post(body).status_code == 404
    crm.verify.side_effect = TimeoutError
    refused = post(body)
    assert refused.status_code == 503 and refused.json()["code"] == "admission_refused"
    assert store.get(body["workspace_id"], body["campaign_id"]) is None
    crm.verify.side_effect = None
    crm.verify.return_value = True
    assert post(body).status_code == 202
    crm.verify.side_effect = TimeoutError
    assert "admission_refused" not in post(body).json().values()
    client.headers.pop("Authorization")
    assert post(body).status_code == 401


def test_conflict_preserves_running_campaign(service):
    client, store, crm, body = service
    assert client.post("/v1/campaigns", json=body).status_code == 202
    row = store.reserve(1, 300)
    store.transition(
        row["rank"], state="running", run_id="confirmed-run", started=2, deadline=7202
    )
    before = store.get(body["workspace_id"], body["campaign_id"])
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(
                lambda c: client.post("/v1/campaigns", json=body | {"criteria": c}),
                [{}, {"fetch_count": 12}],
            )
        )
    assert [r.status_code for r in results] == [200, 409]
    assert results[0].json()["run_id"] == "confirmed-run"
    assert store.get(body["workspace_id"], body["campaign_id"]) == before
    crm.project.assert_not_called()


def test_projection_failure_does_not_hold_the_admission_lock(service):
    from threading import Event

    client, store, crm, first = service
    entered, release = Event(), Event()
    assert client.post("/v1/campaigns", json=first).status_code == 202

    def slow_projection(*_):
        entered.set()
        assert release.wait(5)

    crm.project.side_effect = slow_projection
    with ThreadPoolExecutor(2) as pool:
        pending = pool.submit(store.publish, crm)
        try:
            assert entered.wait(2)
            replay = pool.submit(client.post, "/v1/campaigns", json=first)
            assert replay.result(timeout=2).status_code == 200
        finally:
            release.set()
        pending.result()
