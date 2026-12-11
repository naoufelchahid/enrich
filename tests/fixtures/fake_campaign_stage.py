"""Quatre étapes déterministes pour la recette locale."""

import json
from pathlib import Path
import sys

data = json.load(sys.stdin)
stage = sys.argv[1]
criteria = json.loads(Path(data["criteria_ref"]).read_text())
if stage == "collecte":
    Path("leads.sqlite").touch()
else:
    assert Path(data["previous"]["artifacts"]["db"]).is_file()
    assert data["previous"]["archive_id"] == data["campaign_id"]
result = dict(
    campaign_id=data["campaign_id"],
    stage=stage,
    artifacts={"db": "leads.sqlite"},
    counters={"rows": criteria["fetch_count"]},
    archive_id=data["campaign_id"],
)
with Path("stage-trace.jsonl").open("a") as stream:
    print(json.dumps(result), file=stream)
print(json.dumps(result))
