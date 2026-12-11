"""Configuration commune au service et au worker."""
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    workspace_id: str
    account_id: str
    twenty_url: str
    service_secret: str = field(repr=False)
    twenty_api_key: str = field(repr=False)
    apify_token: str = field(repr=False)
    data_dir: Path
    database_path: Path
    archive_dir: Path
    work_dir: Path
    graph_path: Path
    start_timeout: int
    run_timeout: int
    reconcile_max_interval: int

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None):
        source = os.environ if env is None else env

        def required(key):
            value = source.get(key)
            if not value or not value.strip():
                raise ValueError(f"Variable obligatoire : {key}")
            return value

        def seconds(key, default):
            try:
                value = int(source.get(key, default))
                if value > 0:
                    return value
            except ValueError:
                pass
            raise ValueError(f"{key} doit être un entier positif")

        root = Path(required("ENRICH_DATA_DIR")).resolve()
        work = Path(source.get("ENRICH_WORK_DIR", root / "runs")).resolve()
        archive = Path(source.get("ENRICH_ARCHIVE_DIR", root / "campagne payloads")).resolve()
        database = Path(source.get("ENRICH_DATABASE_PATH", root / "queue.sqlite")).resolve()
        if archive.is_relative_to(work) or work.is_relative_to(archive) or database.is_relative_to(work):
            raise ValueError("Les fichiers persistants doivent être séparés du répertoire de travail")
        return cls(
            workspace_id=required("ENRICH_WORKSPACE_ID"), account_id=required("ENRICH_ACCOUNT_ID"),
            twenty_url=required("TWENTY_API_URL"), service_secret=required("ENRICH_SERVICE_SECRET"),
            twenty_api_key=required("TWENTY_API_KEY"), apify_token=required("APIFY_TOKEN"),
            data_dir=root, database_path=database, archive_dir=archive, work_dir=work,
            graph_path=Path(required("ENRICH_GRAPH_PATH")).resolve(),
            start_timeout=seconds("ENRICH_START_TIMEOUT", 300),
            run_timeout=seconds("ENRICH_RUN_TIMEOUT", 7200),
            reconcile_max_interval=seconds("ENRICH_RECONCILE_MAX_INTERVAL", 60),
        )
