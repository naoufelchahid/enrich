import json
from pathlib import Path
from enrich.nodes.protocol import run_stage
from enrich.run_data import work_db


def filter_rows(work, previous):
    submitted = 0
    with work_db(work, previous) as db, db:
        for rank, raw in db.execute("SELECT rank,raw FROM leads ORDER BY rank"):
            email = json.loads(raw).get("email")
            address = email.strip().casefold() if isinstance(email, str) else ""
            submitted += bool(address)
            db.execute(
                "UPDATE leads SET address=?,category=NULL WHERE rank=?",
                (address or None, rank),
            )
    counters = dict(
        previous["counters"],
        submitted=submitted,
        missing_emails=previous["counters"]["rows"] - submitted,
    )
    return dict(previous, stage="normalisation", counters=counters)


if __name__ == "__main__":
    raise SystemExit(
        run_stage(
            "normalisation",
            lambda m: filter_rows(Path.cwd(), m["previous"]),
            Path.cwd(),
        )
    )
