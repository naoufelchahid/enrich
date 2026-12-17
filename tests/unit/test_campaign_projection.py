from unittest.mock import Mock

from enrich.storage import Store


def test_latest_projection_survives_restart(storage):
    path = storage / "queue.sqlite"
    q = Store(path)
    q.refuse("ws", "a")
    q.admit("ws", "a", {}, 0)
    crm = Mock()
    crm.project.side_effect = TimeoutError
    try:
        q.publish(crm)
    except TimeoutError:
        pass
    crm.project.side_effect = None
    Store(path).publish(crm)
    assert crm.project.call_args.args[2]["state"] == "queued"
    count = crm.project.call_count
    q.publish(crm)
    assert crm.project.call_count == count


def test_remote_rejects_late_refusal(config_env):
    import httpx
    from enrich.config import Settings
    from enrich.crm import Twenty

    remote = {"projectionVersion": 0}

    def rest(request):
        import json

        if request.method == "GET":
            return httpx.Response(200, json={"data": {"sectorCampaign": remote}})
        patch = json.loads(request.content)
        version = patch["projectionVersion"]
        assert f"projectionVersion[lt]:{version}" in request.url.params["filter"]
        assert "id[eq]:a" in request.url.params["filter"]
        applied = version > remote["projectionVersion"]
        if applied:
            remote.update(patch)
        return httpx.Response(
            200, json={"data": {"updateSectorCampaigns": [remote] if applied else []}}
        )

    crm = Twenty(Settings.from_env(config_env))
    crm.client.close()
    crm.client = httpx.Client(
        base_url="http://test/rest/", transport=httpx.MockTransport(rest)
    )
    workspace = config_env["ENRICH_WORKSPACE_ID"]
    crm.project(workspace, "a", {"state": "queued", "projectionVersion": 2})
    crm.project(
        workspace, "a", {"state": "failed", "reason": "launch", "projectionVersion": 1}
    )
    assert remote["campaignState"] == "queued"


def test_provisional_projection_keeps_qualification_links_and_refusals(storage):
    q = Store(storage / "queue.sqlite")
    _, campaign = q.admit("ws", "a", {}, 0)
    rank = campaign["rank"]
    q.transition(
        rank,
        state="running",
        snapshot={"counters": {"rows": 8, "good_contacts": 5, "batch_duplicates": 1}},
    )
    with q.transaction() as db:
        db.executemany(
            """INSERT INTO writes(rank,operation,kind,resolved,outcome,crm_id,linked_id,payload,reason)
               VALUES(?,?,'people',?,?,?,?, '{}',?)""",
            [
                (rank, "email:a", 1, "created", "reserved", "confirmed", None),
                (rank, "email:b", 1, "existing", "other", "other", None),
                (rank, "email:c", 1, "refused", None, None, "Champ invalide"),
                (rank, "email:d", 0, None, "pending", None, None),
            ],
        )
    q.transition(rank, snapshot={"activeStage": "importation"})
    crm = Mock()
    q.publish(crm)
    snapshot = crm.project.call_args.args[2]
    assert snapshot["createdPeople"] == ["confirmed"]
    assert snapshot["recovery"]["refusals"][0]["reason"] == "Champ invalide"
    assert snapshot["counters"] == dict(
        rows=8,
        good_contacts=5,
        batch_duplicates=1,
        existing_contacts=1,
        created_people=1,
        created_companies=0,
        created_with_linkedin=0,
        import_refusals=1,
        uncertain_operations=1,
        remaining=1,
    )
    with q.transaction() as db:
        db.execute(
            "UPDATE writes SET resolved=1,outcome='existing' WHERE operation='email:d'"
        )
    q.transition(rank, state="partial")
    q.publish(crm)
    closed = crm.project.call_args.args[2]
    assert closed["createdPeople"] == ["confirmed"]
    assert (
        closed["counters"]["remaining"]
        == closed["counters"]["uncertain_operations"]
        == 0
    )
    assert "submitted" not in closed["counters"]


def test_legacy_untyped_write_keeps_unknown_counters(storage):
    q = Store(storage / "queue.sqlite")
    _, campaign = q.admit("ws", "a", {}, 0)
    rank = campaign["rank"]
    with q.transaction() as db:
        db.execute(
            "INSERT INTO writes(rank,operation) VALUES(?,?)", (rank, "historique")
        )
    q.transition(rank, state="reconciling", snapshot={"createdPeople": ["ancien"]})
    crm = Mock()
    q.publish(crm)
    snapshot = crm.project.call_args.args[2]
    assert snapshot["createdPeople"] == ["ancien"]
    assert snapshot["counters"] == {"uncertain_operations": 1}
