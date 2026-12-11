import json
import os
from pathlib import Path
from apify_client import ApifyClient
from enrich.nodes.protocol import run_stage
from enrich.run_data import collect_rows


def dataset(actor, inputs):
    client = ApifyClient(os.environ["APIFY_TOKEN"])
    run = client.actor(actor).call(run_input=inputs, logger=None)
    if run is None or run.status != "SUCCEEDED":
        raise RuntimeError("Échec de l’acteur Apify")
    yield from client.dataset(run.default_dataset_id).iterate_items(clean=False)


def collect(message):
    criteria = json.loads(Path(message["criteria_ref"]).read_text())
    archive = (
        os.environ.get("ENRICH_ARCHIVE_DIR")
        or Path(os.environ["ENRICH_DATA_DIR"]) / "campagne payloads"
    )
    return collect_rows(
        Path.cwd(),
        archive,
        message["campaign_id"],
        criteria["file_name"],
        dataset("code_crafter/leads-finder", criteria),
    )


if __name__ == "__main__":
    raise SystemExit(run_stage("collecte", collect, Path.cwd()))
