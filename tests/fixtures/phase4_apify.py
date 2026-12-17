"""Exécuter le module réel avec deux datasets Apify locaux."""

import json
import runpy
import sys
from pathlib import Path

from enrich.nodes import collect

rows = json.loads(Path(sys.argv[2]).read_text())


def dataset(actor, inputs):
    with Path("actors.jsonl").open("a") as calls:
        print(actor, file=calls)
    if actor == "account56/email-verifier":
        return [
            {"email": email, "result": "ok"} for email in reversed(inputs["emails"])
        ]
    return rows


if sys.argv[1] == "collect":
    from enrich.nodes.protocol import run_stage

    collect.dataset = dataset
    raise SystemExit(run_stage("collecte", collect.collect, Path.cwd()))
collect.dataset = dataset
runpy.run_module("enrich.nodes.verify", run_name="__main__")
