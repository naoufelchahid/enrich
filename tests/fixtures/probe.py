"""Sonde locale utilisant uniquement un jeton fictif."""
import json
from pathlib import Path
import sys
import time

work = Path.cwd()
stage = sys.argv[1]
json.load(sys.stdin)
if stage == "importation":
    assert (work / "token").read_text().strip() == "fixture"
if (work / "pause").exists():
    time.sleep(60)
with (work / "stages").open("a") as trace:
    print(stage, file=trace)
print("null")
