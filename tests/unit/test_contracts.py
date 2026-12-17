import io
import json
from pathlib import Path
from uuid import uuid4

import pytest

from enrich.config import Settings
from enrich.criteria import CriteriaError, fingerprint, validate
from enrich.nodes.protocol import resolve_artifact, run_stage

DOCS = Path(__file__).resolve().parents[2] / "prompt documentation " / "001"


def test_settings(config_env, storage):
    settings = Settings.from_env(config_env)
    assert settings.data_dir == storage
    assert (settings.start_timeout, settings.run_timeout) == (300, 7200)
    assert "fixture-secret" not in repr(settings)
    for key, field in [("START_TIMEOUT", "start_timeout"), ("RUN_TIMEOUT", "run_timeout"),
                       ("RECONCILE_MAX_INTERVAL", "reconcile_max_interval")]:
        env_key = f"ENRICH_{key}"
        assert getattr(Settings.from_env(config_env | {env_key: "17"}), field) == 17
        with pytest.raises(ValueError, match=env_key):
            Settings.from_env(config_env | {env_key: "0"})
    del config_env["TWENTY_API_KEY"]
    with pytest.raises(ValueError, match="TWENTY_API_KEY"):
        Settings.from_env(config_env)


def test_reference():
    template = json.loads((DOCS / "apify-leads-finder-payload.template.json").read_text())
    assert validate(template) == template
    defaults = validate({})
    assert defaults["fetch_count"] == 100 and defaults["file_name"] == "Prospects"
    assert defaults["contact_location"] == [] and "min_revenue" not in defaults
    assert fingerprint({}) == fingerprint(defaults)


def test_fingerprints():
    original = {"fetch_count": 17, "company_industry": ["construction", "information technology & services"]}
    reordered = dict(reversed(original.items()))
    repeated = original | {"company_industry": list(reversed(original["company_industry"])) + ["construction"]}
    removed = original | {"company_industry": ["construction"]}
    moved = removed | {"company_not_industry": ["information technology & services"]}
    assert fingerprint(original) == fingerprint(reordered) == fingerprint(repeated)
    assert validate(repeated)["company_industry"] == repeated["company_industry"]
    assert len({fingerprint(original), fingerprint(removed), fingerprint(moved)}) == 3
    assert fingerprint({"contact_city": ["Paris"]}) != fingerprint({"contact_city": ["paris"]})


def test_field_errors():
    with pytest.raises(CriteriaError) as exc:
        validate({"fetch_count": False, "email_status": ["invalid"], "extra": 0})
    assert set(exc.value.errors) == {"fetch_count", "email_status", "extra"}
    with pytest.raises(CriteriaError) as exc:
        validate({"min_revenue": "1B", "max_revenue": "100M"})
    assert "max_revenue" in exc.value.errors


def test_artifacts(storage):
    run = storage / "run"
    run.mkdir()
    (run / "outside").symlink_to(storage, target_is_directory=True)
    assert resolve_artifact(run, "data/db") == run / "data/db"
    for bad in ("", ".", "../db", "outside/db", str(storage)):
        with pytest.raises(ValueError):
            resolve_artifact(run, bad)


def test_script_protocol(storage):
    campaign = str(uuid4())
    payload = {"campaign_id": campaign}
    def collect(data):
        return {**data, "stage": "collect", "artifacts": {"db": "db.sqlite"},
                "archive_id": campaign, "counters": {"rows": 0}}

    def invoke(raw, handler):
        out, err = io.StringIO(), io.StringIO()
        code = run_stage("collect", handler, storage, io.StringIO(raw), out, err)
        return code, out.getvalue(), err.getvalue()

    code, out, err = invoke(json.dumps(payload), collect)
    assert (code, json.loads(out), err) == (0, collect(payload), "")
    for raw, handler in [
        ("{} {}", collect),
        (json.dumps(payload), lambda data: collect(data) | {"archive_id": "../archive"}),
        (json.dumps(payload), lambda data: collect(data) | {"archive_id": str(uuid4())}),
        (json.dumps(payload), lambda data: collect(data) | {"artifacts": {"db": "../db"}}),
    ]:
        code, out, err = invoke(raw, handler)
        assert code != 0 and out == "" and err


def test_schema_in_package_matches_source():
    from importlib.resources import files

    name = "apify-leads-finder-input.schema.json"
    assert files("enrich").joinpath(name).read_bytes() == (DOCS / name).read_bytes()


@pytest.mark.parametrize("value", [0, -1, "100", True])
def test_invalid_volume(value):
    with pytest.raises(CriteriaError) as exc:
        validate({"fetch_count": value})
    assert "fetch_count" in exc.value.errors


def test_archive_outside_work(config_env, storage):
    config_env["ENRICH_ARCHIVE_DIR"] = str(storage / "runs" / "payloads")
    with pytest.raises(ValueError):
        Settings.from_env(config_env)
