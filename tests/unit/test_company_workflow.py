from copy import deepcopy
from uuid import uuid4

import pytest

from enrich.company_workflow import protect_trigger


def test_standard_trigger_keeps_source_filters_and_explicit_company():
    group = {"id": str(uuid4()), "logicalOperator": "AND"}
    source = {
        "type": "ACTOR",
        "operand": "IS_NOT",
        "stepFilterGroupId": group["id"],
        "positionInStepFilterGroup": 1,
    }
    original = {
        "settings": {
            "eventName": "person.upserted",
            "filter": {"stepFilters": [source], "stepFilterGroups": [group]},
        }
    }
    saved = deepcopy(original)
    field = str(uuid4())
    result = protect_trigger(original, field)
    filters = result["settings"]["filter"]["stepFilters"]
    assert original == saved
    assert filters[0] == source
    assert filters[1]["stepOutputKey"] == "{{trigger.properties.after.companyId}}"
    assert filters[1]["fieldMetadataId"] == field
    assert filters[1]["stepFilterGroupId"] == group["id"]
    assert filters[1]["operand"] == "IS_EMPTY"
    assert protect_trigger(result, field) == result
    group["logicalOperator"] = "OR"
    with pytest.raises(ValueError, match="Groupes personnalisés"):
        protect_trigger(original, field)
