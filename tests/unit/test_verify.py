import json
import sqlite3
from uuid import uuid4
import pytest
from enrich.run_data import collect_rows
from enrich.nodes.filter_emails import filter_rows
from enrich.nodes.verify import verify_rows, FIELDS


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
    answers = [dict(email="other", result="invalid")]
    answers.extend(
        dict(email="a@b.c", result=s, subresult=str(i if different else 0))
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
