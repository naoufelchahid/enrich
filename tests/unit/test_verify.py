import json
import sqlite3
from uuid import uuid4

import pytest

from enrich.nodes.filter_emails import filter_rows
from enrich.nodes.verify import FIELDS, verify_rows
from enrich.run_data import collect_rows


@pytest.mark.parametrize(
    "statuses,category",
    [
        (["ok", "ok"], "ok"),
        (["ok", "invalid"], "unverified"),
        (["ok", ""], "unverified"),
        (["invalid", "invalid"], "invalid"),
        ([], "unverified"),
        (["unknown"], "unknown"),
        (["catch_all"], "catch_all"),
        (["OK"], "other"),
    ],
)
@pytest.mark.parametrize("different", [False, True])
def test_verdicts(tmp_path, statuses, category, different):
    rows = [
        {"email": " A@b.c ", "linkedin": "profile"},
        {"email": "a@B.C"},
        {"email": "other"},
    ]
    prev = filter_rows(
        tmp_path, collect_rows(tmp_path, tmp_path / "arc", str(uuid4()), "t", rows)
    )
    answers = [{"email": "other", "result": "invalid"}]
    answers.extend(
        {"email": "a@b.c", "result": s, "subresult": str(i if different else 0)}
        for i, s in enumerate(statuses)
    )
    res = verify_rows(tmp_path, prev, lambda emails: answers)
    assert res["counters"]["categories"][category] == 2 + int(category == "invalid")
    assert res["counters"]["good_contacts"] == (2 if category == "ok" else 0)
    assert res["counters"]["good_with_linkedin"] == int(category == "ok")
    with sqlite3.connect(tmp_path / res["artifacts"]["db"]) as db:
        saved = [
            json.loads(r[0])
            for r in db.execute(
                "select payload from verdicts where address='a@b.c' order by rowid"
            )
        ]
        assert all(set(v) == set(FIELDS) for v in saved)
        assert [v["subresult"] for v in saved] == [v["subresult"] for v in answers[1:]]


def test_empty_and_global_failure(tmp_path):
    def unavailable(emails):
        raise TimeoutError

    for rows in ([], [{"email": "a@b.c"}]):
        prev = filter_rows(
            tmp_path, collect_rows(tmp_path, tmp_path / "arc", str(uuid4()), "t", rows)
        )
        if rows:
            with pytest.raises(TimeoutError):
                verify_rows(tmp_path, prev, unavailable)
        else:
            assert (
                verify_rows(tmp_path, prev, unavailable)["counters"]["good_contacts"]
                == 0
            )


def test_qualified_checkpoint_survives_restart(tmp_path):
    campaign = str(uuid4())
    batch = collect_rows(tmp_path, tmp_path / "archive", campaign, "lot", [])
    previous = verify_rows(tmp_path, filter_rows(tmp_path, batch), lambda _: [])
    from enrich.run_data import qualified_batch

    assert qualified_batch(tmp_path, campaign) == previous


def test_legacy_batch_requires_saved_verdicts_and_campaign_identity(tmp_path):
    from enrich.run_data import progress, qualified_batch

    campaign = str(uuid4())
    collected = collect_rows(
        tmp_path, tmp_path / "archive", campaign, "old", [{"email": "a@example.test"}]
    )
    batch = verify_rows(
        tmp_path,
        filter_rows(tmp_path, collected),
        lambda _: [{"email": "a@example.test", "result": "ok"}],
    )
    (tmp_path / "qualified.json").unlink()
    progress(
        tmp_path,
        activeStage="importation",
        confirmedStage="qualite",
        archive_id=campaign,
        counters=batch["counters"],
    )
    restored = qualified_batch(tmp_path, campaign)
    assert restored["counters"] == batch["counters"]
    # A resumed importer returns the retained batch plus its final import result.
    from pathlib import Path

    graph = json.loads(
        (
            Path(__file__).resolve().parents[2]
            / "graphs/recherche-par-secteur/graph.json"
        ).read_text()
    )

    def nodes(value):
        if isinstance(value, dict):
            yield value
            for child in value.values():
                yield from nodes(child)
        elif isinstance(value, list):
            for child in value:
                yield from nodes(child)

    importer = next(n for n in nodes(graph) if n.get("name") == "importation")
    required = {k for k, f in importer["output"]["fields"].items() if f["required"]}
    assert required <= restored.keys() | {"createdPeople", "proposedState"}
    progress(tmp_path, confirmedStage="verification_import")
    assert qualified_batch(tmp_path, campaign) == restored
    with pytest.raises(ValueError):
        qualified_batch(tmp_path, str(uuid4()))


def test_old_qualified_line_requires_its_verdict(tmp_path):
    import sqlite3

    from enrich.run_data import progress, qualified_batch

    campaign = str(uuid4())
    raw = {"email": "old@example.test"}
    batch = collect_rows(tmp_path, tmp_path / "archive", campaign, "old", [raw])
    verify_rows(
        tmp_path,
        filter_rows(tmp_path, batch),
        lambda _: [{"email": raw["email"], "result": "ok"}],
    )
    (tmp_path / "qualified.json").unlink()
    progress(tmp_path, confirmedStage="qualite", archive_id=campaign)
    with sqlite3.connect(tmp_path / "leads.sqlite") as db:
        db.execute("DELETE FROM verdicts")
    with pytest.raises(ValueError, match="Verdicts"):
        qualified_batch(tmp_path, campaign)
