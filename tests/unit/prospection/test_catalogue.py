import pytest

from evaluation.prospection.catalogue import Incomplet, charger, indexer


def test_catalogue():
    c = charger()
    assert len(c) == 194
    assert sum("expected_calls" in x.prive for x in c.values()) == 137
    a = next(
        x
        for x in c.values()
        if x.role == "recherche"
        and "search" in x.prive["allowed_tools"]
        and not x.prive["mock_tools"]
    )
    assert "expected_output" not in a.entree()
    a.entree().clear()
    assert a.entree()
    with pytest.raises(Incomplet):
        a.simulation().appel("search", {})
    with pytest.raises(ValueError):
        indexer([a, a])
