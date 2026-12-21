"""Contrôles statiques du graphe et des traces de recette hors ligne."""

import ast
import json
import os
import re
from pathlib import Path

import pytest

from enrich.zeroshot import verifier_noeuds

PREUVES = Path("archives/2026-12-21/specs/003-prospection-ia/preuves")
AGENTS = {
    "recherche",
    "identification",
    "persona",
    "angle",
    "writer",
    "reviewer",
    "operation_sender",
    "sender",
}


def workers(obj):
    if isinstance(obj, dict):
        if "worker" in obj:
            yield obj["name"], obj["worker"]
        for value in obj.values():
            yield from workers(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from workers(value)


@pytest.mark.parametrize(
    "nom,module,agents",
    [("pilotage", "pilotage", set()), ("individuelle", "individuel", AGENTS)],
)
def test_separation(nom, module, agents):
    base = Path("graphs") / ("prospection-" + nom)
    graph, runtime = [
        json.loads((base / f"{f}.json").read_text()) for f in ("graph", "runtime")
    ]
    nodes = runtime["nodes"]
    verifier_noeuds(nodes)
    assert graph["policy"]["default"] == "deny"
    assert runtime["harness"] == "codex" and not any(runtime["activeMemory"].values())
    assert {k for k, v in nodes.items() if v["kind"] == "agent"} == agents
    liaisons = list(workers(graph["root"]))
    assert {k for k, _ in liaisons} == set(nodes)
    for k, worker in liaisons:
        node = nodes[k]
        assert worker == f"{k}.{node['kind']}@1"
        if k in agents:
            assert node["sessionScope"] in ("execution", "node_instance")
            assert node["harnessConfig"]["args"] == [
                "-c",
                'sandbox_mode="read-only"',
                "-c",
                "mcp_servers={}",
            ]
        else:
            assert node == {
                "kind": "script",
                "command": ["python3", "-m", "enrich.prospection." + module, k],
            }


def test_aucun_lancement_codex_python():
    paths = [Path("src/enrich/worker.py"), Path("src/enrich/zeroshot.py")]
    for base in ("src/enrich/prospection", "evaluation/prospection"):
        paths.extend(Path(base).rglob("*.py"))
    for path in paths:
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert not re.search(
                    r"\bcodex\b|app[-_ ]server", node.value, re.IGNORECASE
                ), path
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                assert "codex" not in ast.unparse(node).lower(), path


SECRET = re.compile(rb"""(?ix)
    -----BEGIN\s(?:RSA\s|EC\s|OPENSSH\s)?PRIVATE\sKEY-----
    |\b(?:sk-|ghp_|github_pat_)[a-z0-9_-]{18,}
    |\bbearer\s+[a-z0-9._-]{10,}
    |(?:api[_-]?key|password|access_token|client_secret)["']?\s*[:=]\s*["']?[^"'\s,}]{6,}
""")


def test_traces_sans_secret():
    assert SECRET.search(b'{"api_key":"sentinelle"}')
    roots = [PREUVES]
    if extra := os.getenv("ENRICH_TRACES_ISOLEES"):
        assert (Path(extra) / "trace.ndjson").is_file()
        roots.append(Path(extra))
    for root in roots:
        for path in root.rglob("*"):
            if path.is_file() and path.suffix != ".md":
                assert not SECRET.search(path.read_bytes()), path
