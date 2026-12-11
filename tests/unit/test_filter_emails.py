from uuid import uuid4
from enrich.run_data import collect_rows
from enrich.nodes.filter_emails import filter_rows


def test_filter_primary_only(tmp_path):
    rows = [
        {},
        {"email": None},
        {"email": ""},
        {"email": "  ", "personal_email": "other"},
        {"email": " A@B.C "},
    ]
    previous = collect_rows(tmp_path, tmp_path / "archives", str(uuid4()), "test", rows)
    result = filter_rows(tmp_path, previous)
    assert result["counters"]["missing_emails"] == 4
    assert result["counters"]["submitted"] == 1
