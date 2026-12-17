"""Vérificateur script du graphe sectoriel."""

import json
import sys
import time
from pathlib import Path

from enrich.nodes.import_contacts import import_api
from enrich.run_data import progress


def main():
    message = json.load(sys.stdin)
    work = Path.cwd()
    progress(work, activeStage="verification_import")
    with import_api(message) as request:
        result = request({"verify": True})
    decision = result["decision"]
    changes = {"recovery": result, "confirmedStage": "verification_import"}
    if decision == "suspend":
        changes["proposedState"] = "suspended"
    if decision == "close":
        changes["proposedState"] = (
            "partial" if result["counters"]["import_refusals"] else "succeeded"
        )
    progress(work, **changes)
    if decision == "recheck":
        time.sleep(result["delay"])
    print(
        json.dumps(
            {
                "output": {"imports": ["run"] if decision == "resume" else []},
                "signals": {"decision": decision},
                "diagnostic": None,
            }
        )
    )


if __name__ == "__main__":
    main()
