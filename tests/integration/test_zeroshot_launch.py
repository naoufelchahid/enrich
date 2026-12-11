import json
from pathlib import Path
import shutil
import time
from uuid import uuid4
from unittest.mock import Mock
from fastapi.testclient import TestClient
from enrich.api import create_app
from enrich.worker import Worker

import pytest

from enrich.config import Settings
from enrich.storage import Store
from enrich.zeroshot import Zeroshot


@pytest.mark.skipif(not shutil.which("zeroshot"), reason="CLI Zeroshot local requis")
def test_campaign_graph(config_env, storage):
    fixtures = Path(__file__).resolve().parents[1] / "fixtures"
    graph = storage / "graph.json"
    shutil.copy(fixtures / "zeroshot-campaign-graph.json", graph)
    runtime = json.loads((fixtures / "zeroshot-smoke-runtime.json").read_text())
    for stage, binding in runtime["nodes"].items():
        binding["command"] = [
            "python3",
            str(fixtures / "fake_campaign_stage.py"),
            stage,
        ]
    graph.with_name("runtime.json").write_text(json.dumps(runtime))
    cfg = Settings.from_env(config_env | {"ENRICH_GRAPH_PATH": str(graph)})
    store = Store(cfg.database_path)
    crm = Mock()
    crm.verify.return_value = True
    client = TestClient(create_app(cfg, store, crm))
    client.headers["Authorization"] = "Bearer " + cfg.service_secret
    campaign = str(uuid4())
    body = {
        "workspace_id": cfg.workspace_id,
        "campaign_id": campaign,
        "criteria": {"fetch_count": 7},
    }
    assert client.post("/v1/campaigns", json=body).status_code == 202
    runner = Zeroshot(cfg)
    worker = Worker(cfg, store, runner)
    worker.tick(time.time())
    row = store.get(cfg.workspace_id, campaign)
    run = row["run_id"]
    assert client.post("/v1/campaigns", json=body).json()["run_id"] == run
    assert runner.submit(row) == run
    assert runner.lookup(row) == (run, False)
    limit = time.monotonic() + 45
    while not runner.stopped(run) and time.monotonic() < limit:
        time.sleep(0.2)
    observation = runner.observe(run)
    assert observation["started"] and observation["terminal"] == "succeeded"
    trace = (
        (cfg.work_dir / row["campaign_id"] / "stage-trace.jsonl")
        .read_text()
        .splitlines()
    )
    stages = [json.loads(line) for line in trace]
    assert [s["stage"] for s in stages] == list(runtime["nodes"])
    assert all(s["counters"] == {"rows": 7} for s in stages)

    worker.tick(time.time())
    assert store.get(cfg.workspace_id, campaign)["state"] == "succeeded"
    store.publish(crm)
    assert crm.project.call_args.args[2]["counters"] == {"rows": 7}
