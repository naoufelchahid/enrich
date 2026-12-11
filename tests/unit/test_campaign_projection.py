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
