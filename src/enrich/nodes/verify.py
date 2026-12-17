from collections import defaultdict
import json
from pathlib import Path
from enrich.nodes.collect import dataset
from enrich.nodes.protocol import run_stage
from enrich.run_data import present, work_db

FIELDS = (
    "quality",
    "result",
    "resultcode",
    "subresult",
    "free",
    "role",
    "didyoumean",
    "error",
)
KNOWN = ("ok", "catch_all", "unknown", "invalid")


def verdict(values):
    if len(values) != 1:
        return "unverified"
    value = next(iter(values))
    if not value or not value.strip():
        return "unverified"
    return value if value in KNOWN else "other"


def verify_rows(work, previous, lookup):
    groups = defaultdict(set)
    categories = dict.fromkeys((*KNOWN, "other", "unverified"), 0)
    linkedin = 0
    with work_db(work, previous) as db, db:
        addresses = [
            r[0]
            for r in db.execute(
                "SELECT DISTINCT address FROM leads WHERE address IS NOT NULL"
            )
        ]
        db.execute(
            "CREATE TABLE IF NOT EXISTS verdicts(address TEXT,payload TEXT NOT NULL)"
        )
        db.execute("DELETE FROM verdicts")
        for row in lookup(addresses) if addresses else ():
            email = row.get("email")
            address = email.strip().casefold() if isinstance(email, str) else ""
            fields = {key: row.get(key) for key in FIELDS}
            result = fields["result"]
            groups[address].add(result if isinstance(result, str) else None)
            db.execute(
                "INSERT INTO verdicts VALUES(?,?)", (address, json.dumps(fields))
            )
        for rank, address, raw in db.execute(
            "SELECT rank,address,raw FROM leads WHERE address IS NOT NULL"
        ):
            category = verdict(groups[address])
            categories[category] += 1
            linkedin += category == "ok" and present(json.loads(raw).get("linkedin"))
            db.execute("UPDATE leads SET category=? WHERE rank=?", (category, rank))
    batch = dict(
        previous,
        stage="qualite",
        counters=dict(
            previous["counters"],
            categories=categories,
            good_contacts=categories["ok"],
            good_with_linkedin=linkedin,
        ),
    )

    temporary = work / "qualified.tmp"
    temporary.write_text(json.dumps(batch))
    temporary.replace(work / "qualified.json")
    return batch


def verify(message):
    return verify_rows(
        Path.cwd(),
        message["previous"],
        lambda emails: dataset("account56/email-verifier", {"emails": emails}),
    )


if __name__ == "__main__":
    raise SystemExit(run_stage("qualite", verify, Path.cwd()))
