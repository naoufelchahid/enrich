import json
import shutil
from uuid import uuid4

import pytest

from enrich.run_data import archive_path, collect_rows


def test_order_coverage_and_durable_reference(tmp_path):
    rows = [{"email": " ", "linkedin": "p"}, {"email": "a", "job_title": "x"}, {}]
    paths = []
    for _ in range(2):
        campaign = str(uuid4())
        work = tmp_path / campaign
        work.mkdir()
        result = collect_rows(
            work, tmp_path / "archives", campaign, "../same/name", iter(rows)
        )
        assert result["counters"]["coverage"] == dict(
            email=1, linkedin=1, job_title=1, company_domain=0
        )
        assert (work / result["artifacts"]["db"]).is_file()
        shutil.rmtree(work)
        path = archive_path(tmp_path / "archives", campaign)
        assert path.parent.name == campaign
        assert json.loads(path.read_text()) == rows
        paths.append(path)
    assert paths[0] != paths[1]


def test_interrupted_dataset_never_publishes(tmp_path):
    def broken():
        yield {}
        raise TimeoutError

    with pytest.raises(TimeoutError):
        collect_rows(tmp_path, tmp_path / "archives", str(uuid4()), "test", broken())
    assert not list((tmp_path / "archives").rglob("*.json"))


def test_actor_error_is_archived_but_never_imported(tmp_path):
    campaign = str(uuid4())
    error = {"error": "Users on the free Apify plan can run the actor through the UI and not via other methods."}
    with pytest.raises(RuntimeError):
        collect_rows(tmp_path, tmp_path / "archives", campaign, "BTP", [error])
    assert json.loads(archive_path(tmp_path / "archives", campaign).read_text()) == [error]
    status = json.loads((tmp_path / "progress.json").read_text())
    assert "forfait gratuit" in status["collectionError"]
    assert status["counters"]["rows"] == 0
    assert not (tmp_path / "leads.sqlite").exists()
