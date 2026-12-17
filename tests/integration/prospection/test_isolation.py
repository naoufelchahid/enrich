import json
import subprocess
from pathlib import Path


def test_graphe(tmp_path):
    root = Path("tests/fixtures/prospection")
    runtime = json.loads((root / "runtime.json").read_text())
    assert runtime["nodes"]["sonde"]["kind"] == "agent"
    assert not runtime["activeMemory"]["graph"]
    result = subprocess.run(
        ["evaluation/prospection/run.sh", "--validate-only"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    refused = subprocess.run(
        ["evaluation/prospection/run.sh", str(tmp_path)],
        check=False,
        capture_output=True,
    )
    assert refused.returncode != 0 and not list(tmp_path.iterdir())


def test_sonde_native(tmp_path):
    dest = tmp_path / "traces"
    subprocess.run(
        ["evaluation/prospection/run.sh", "--sonde", str(dest)], check=True, timeout=75
    )
    turns = [
        json.loads(line) for line in (dest / "tours.jsonl").read_text().splitlines()
    ]
    assert [t["turn"] for t in turns] == [1, 2, 3]
    assert all(set(t["tools"]) <= {"message_user"} for t in turns)
    assert len({t["session"] for t in turns}) == 1
    assert (
        json.loads((dest / "trace.ndjson").read_text().splitlines()[-1])["status"][
            "terminalResult"
        ]["status"]
        == "succeeded"
    )
    assert json.loads((dest / "isolation.json").read_text()) == {
        "reseau_externe": False,
        "configuration_personnelle": False,
    }
