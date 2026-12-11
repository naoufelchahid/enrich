from datetime import datetime, timezone
from unittest.mock import Mock

import pytest


@pytest.fixture
def clock():
    return Mock(return_value=datetime(2026, 1, 1, tzinfo=timezone.utc))


@pytest.fixture
def storage(tmp_path):
    return tmp_path


@pytest.fixture
def integrations():
    return {name: Mock(name=name) for name in ("twenty", "apify", "zeroshot")}


@pytest.fixture
def config_env(storage):
    return {
        "ENRICH_WORKSPACE_ID": "test-workspace",
        "ENRICH_ACCOUNT_ID": "test-member",
        "ENRICH_SERVICE_SECRET": "fixture-secret",
        "TWENTY_API_URL": "http://localhost:3005",
        "TWENTY_API_KEY": "fixture-key",
        "APIFY_TOKEN": "fixture-token",
        "ENRICH_DATA_DIR": str(storage),
        "ENRICH_GRAPH_PATH": str(storage / "graph.json"),
    }
