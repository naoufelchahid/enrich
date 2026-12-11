"""Import séquentiel des premières lignes admissibles dans l'ordre source."""

import json
import os
import time
from pathlib import Path

import httpx

from enrich.nodes.protocol import run_stage
from enrich.run_data import progress, work_db


def import_rows(work, previous, request):
    seen = set()
    with work_db(work, previous) as db:
        (duplicates,) = db.execute("""SELECT count(*) - count(DISTINCT address)
                                     FROM leads WHERE category='ok'""").fetchone()
        progress(work, counters=dict(previous["counters"], batch_duplicates=duplicates))
        for address, raw in db.execute(
            "SELECT address,raw FROM leads WHERE category='ok' ORDER BY rank"
        ):
            if address in seen:
                continue
            seen.add(address)
            request({"key": "email:" + address, "row": json.loads(raw)})
    summary = request({"summary": True})
    counts = dict(
        previous["counters"], batch_duplicates=duplicates, **summary["counters"]
    )
    return dict(
        previous,
        stage="importation",
        counters=counts,
        createdPeople=summary["createdPeople"],
        proposedState="partial" if counts["import_refusals"] else "succeeded",
    )


def import_contacts(message):
    deadline = float(os.environ["ENRICH_START_DEADLINE"])
    token = Path(os.environ["ENRICH_RUN_TOKEN_FILE"]).read_text()
    url = (
        os.environ["ENRICH_INTERNAL_URL"].rstrip("/")
        + "/internal/campaigns/"
        + message["campaign_id"]
        + "/import"
    )
    with httpx.Client(
        headers={"Authorization": "Bearer " + token}, timeout=90
    ) as client:

        def request(body):
            while True:
                response = client.post(url, json=body)
                if (
                    response.status_code == 503
                    and response.json().get("code") == "run_start_pending"
                ):
                    remaining = deadline - time.time()
                    if remaining > 0:
                        time.sleep(min(0.5, remaining))
                        continue
                response.raise_for_status()
                return response.json()

        return import_rows(Path.cwd(), message["previous"], request)


if __name__ == "__main__":
    raise SystemExit(run_stage("importation", import_contacts, Path.cwd()))
