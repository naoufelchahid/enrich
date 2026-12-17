from unittest.mock import Mock

import pytest

from enrich.prospection.invitation import inviter
from enrich.prospection.journal import Journal
from enrich.prospection.persona import identifier


@pytest.mark.parametrize(
    "cas,nb",
    [
        ("identifie", 1),
        ("ailleurs", 1),
        ("homonyme", 0),
        ("limite", 0),
        ("pendant", 1),
        ("perte", 1),
        ("indisponible", 0),
    ],
)
def test_signal(dossier, cas, nb):
    j = Journal(dossier().store)
    ref = j.reserver("p", "w", "a", "s", "e", 1)
    signal = identifier(
        j,
        ref,
        {
            "personne_id": "a",
            "profil_id": "li",
            "preuve_id": "lecture",
            "individuel": True,
            "identite": cas != "homonyme",
            "date": "2026-12-16",
        },
    )
    appel = Mock(
        return_value={
            "etat": "limite" if cas == "pendant" else "envoyee",
            "reference": "id",
        }
    )
    if cas == "perte":
        appel.side_effect = TimeoutError
    r = inviter(
        j, signal, appel if cas != "indisponible" else None, limite=cas == "limite"
    )
    if signal:
        assert inviter(j, signal, appel) == r
    assert appel.call_count == nb
    if nb:
        appel.assert_called_once_with("li")


def test_publications_filtrees():
    from datetime import date

    from enrich.prospection.persona import publications

    lire = Mock(
        return_value=[
            {"date": f"2026-12-{n:02}", "langue": "fr", "professionnel": True}
            for n in range(1, 10)
        ]
    )
    jour = date(2026, 12, 16)
    assert (
        publications(lire, jour, identite=True, experience=False, fonction=True) == []
    )
    lire.assert_not_called()
    assert [
        p["date"]
        for p in publications(lire, jour, identite=True, experience=True, fonction=True)
    ] == [f"2026-12-0{n}" for n in range(9, 4, -1)]
