"""Rattrapage limité à la fiche ouverte et aux propositions encore démontrables."""

import json
import sqlite3

from .crm import (
    QUALIFICATION_FIELDS,
    SOURCE_KEYS,
    company_identity,
    map_record,
    source_field,
    source_text,
)
from .run_data import present, qualified_batch, work_db

SOURCE = {"people": "sectorPersonSource", "companies": "sectorCompanySource"}
LABEL = {
    "city": "City",
    "activitySector": "Activity Sector",
    "sectorCompanySize": "Taille de l’entreprise",
    "sectorOriginId": "Campagne d’origine",
}


def matches_operation(raw, kind, operation):
    if not isinstance(raw, dict):
        return False
    if kind == "people":
        address = raw.get("email")
        return (
            isinstance(address, str)
            and operation == "email:" + address.strip().casefold()
        )
    domain, uid = company_identity(map_record(raw, "companies"))
    return bool(domain or uid) and operation == (
        "domain:" + domain if domain else "linkedin:" + uid
    )


def retained_sources(settings, row, kind):
    campaign, rank = row["campaign_id"], row["source_rank"]
    work = settings.work_dir / campaign
    try:
        batch = qualified_batch(work, campaign)
        with work_db(work, batch) as db:
            for (raw,) in db.execute(
                "SELECT raw FROM leads WHERE category='ok' AND (? IS NULL OR rank=?)",
                (rank, rank),
            ):
                data = json.loads(raw)
                if matches_operation(data, kind, row["operation"]):
                    yield data
        return
    except (OSError, KeyError, ValueError, sqlite3.Error):
        pass
    # Older journals may lack the source rank. Conflicting values from matching
    # archived rows then remain ambiguous in the preview.
    for path in (settings.archive_dir / campaign).glob("*.json"):
        try:
            archived = json.loads(path.read_text())
            for index, raw in enumerate(archived):
                if (rank is None or index == int(rank)) and matches_operation(
                    raw, kind, row["operation"]
                ):
                    yield raw
        except (OSError, ValueError, TypeError):
            continue


def evidence(store, settings, workspace, kind, record_id):
    with store.transaction() as db:
        rows = db.execute(
            """SELECT c.campaign_id, w.outcome, w.body, w.source_rank, w.operation
               FROM writes w JOIN campaigns c ON c.rank=w.rank
               WHERE c.workspace=? AND w.kind=? AND w.resolved=1
                 AND w.outcome IN ('existing','created')
                 AND coalesce(w.linked_id,w.crm_id)=?""",
            (workspace, kind, record_id),
        ).fetchall()
    result = []
    for row in rows:
        source = json.loads(row["body"] or "{}").get(SOURCE[kind]) or {}
        result.append((row["campaign_id"], row["outcome"], source))
        for raw in retained_sources(settings, row, kind):
            result.append((row["campaign_id"], row["outcome"], raw))
    return result


def backfill(kind, record, evidence_rows, displayed=None, write=None):
    fields = {}
    modified = 0
    sources = [record.get(SOURCE[kind]) or {}, *(r[2] for r in evidence_rows)]
    candidates = {
        field: {str(s[key]) for s in sources if present(s.get(key))}
        for key, field in QUALIFICATION_FIELDS[kind].items()
    }
    labels = LABEL.copy()
    for key in SOURCE_KEYS[kind]:
        field = source_field(key)
        labels[field] = key
        candidates[field] = {
            source_text(s[key]) for s in sources if present(s.get(key))
        }
    candidates["sectorOriginId"] = {r[0] for r in evidence_rows if r[1] == "created"}
    for field, values in candidates.items():
        previous = record.get(field)
        value = next(iter(values)) if len(values) == 1 else None
        selected = displayed is not None and field in displayed
        if previous not in (None, ""):
            status = "ignoré — renseigné entre-temps" if selected else "déjà renseigné"
        elif len(values) > 1:
            status = "preuves contradictoires"
        elif value is None:
            status = (
                "origine indéterminable"
                if field == "sectorOriginId"
                else "preuve absente"
            )
        elif write is None:
            status = "prévisualisation seule"
        elif not selected:
            status = "proposé"
        elif displayed[field] != value:
            status = "preuve modifiée"
        elif write(field, value, previous):
            modified += 1
            status = "appliqué"
        else:
            status = "ignoré — renseigné entre-temps"
        fields[field] = {"label": labels[field], "status": status, "value": value}
    return {"fields": fields, "modified": modified, "canApply": write is not None}
