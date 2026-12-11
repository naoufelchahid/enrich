"""Critères effectifs et empreinte stable des campagnes."""
from copy import deepcopy
import hashlib
from importlib.resources import files
import json

from jsonschema import Draft202012Validator


SCHEMA = json.loads(files("enrich").joinpath("apify-leads-finder-input.schema.json").read_text())
FIELDS = SCHEMA["properties"]
VALIDATOR = Draft202012Validator(SCHEMA)
REVENUES = FIELDS["min_revenue"]["enum"]  # Bornes en ordre croissant dans le schéma.


class CriteriaError(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("Critères invalides : " + ", ".join(errors))


def validate(criteria):
    if not isinstance(criteria, dict):
        raise CriteriaError({"criteria": ["Un objet JSON est requis"]})
    errors = {key: ["Champ inconnu"] for key in criteria if key not in FIELDS}
    effective = {key: [] for key, spec in FIELDS.items() if spec["type"] == "array"}
    effective.update(fetch_count=100, file_name="Prospects")
    effective.update(deepcopy(criteria))
    for key in ("min_revenue", "max_revenue"):
        if effective.get(key) in (None, ""):
            effective.pop(key, None)
    for error in VALIDATOR.iter_errors(effective):
        key = error.path[0]
        errors.setdefault(key, []).append(error.message)
    count = effective["fetch_count"]
    if type(count) is not int or count < 1:
        errors["fetch_count"] = ["Un entier positif est requis"]
    low, high = effective.get("min_revenue"), effective.get("max_revenue")
    if low in REVENUES and high in REVENUES and REVENUES.index(low) > REVENUES.index(high):
        errors["max_revenue"] = ["Le maximum doit être supérieur ou égal au minimum"]
    if errors:
        raise CriteriaError(errors)
    return effective


def fingerprint(criteria):
    effective = validate(criteria)
    for key, value in effective.items():
        if isinstance(value, list):
            effective[key] = sorted(set(value))
    payload = json.dumps(effective, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()
