from datetime import date

import pytest

from enrich.prospection.recherche import programme, reutilisable
from enrich.prospection.tinyfish import Regulateur


def test_ordre():
    ops = programme(
        "Atlas",
        "Rabat",
        {"contact": "https://atlas.example/", "presentation": "https://atlas.example/"},
    )
    assert [o[0] for o in ops] == [
        "contact",
        "recrutement",
        "presse",
        "salons",
        "appels",
        "partenaires",
        "federations",
    ]
    assert [o[0] for o in programme("Atlas", "Rabat", {}, piste=True)] == [
        "recrutement",
        "presse",
    ]
    assert ops[2][2]["domain_type"] == "news"
    for portee, age, ok in [
        ("entreprise", 30, True),
        ("entreprise", 31, False),
        ("personne", 0, False),
    ]:
        assert (
            reutilisable(
                portee,
                "officiel",
                date(2026, 1, 1),
                None,
                date.fromordinal(date(2026, 1, 1).toordinal() + age),
            )
            == ok
        )


def test_quota(dossier):
    store = dossier().store

    def reg():
        return Regulateur(store, "compte")

    def reserver(t, id="p"):
        return reg().reserver(
            id, "contact", "fetch_content", {"url": "https://atlas.example/"}, t
        )

    assert reserver(0)["etat"] == "attente"
    reg().quota("fetch_content", 1, 100)
    op = reserver(0)
    reg().terminer(op, 1, "limite", retry=8)
    assert reserver(8, "q")["prochain"] == 9
    reg().terminer(reserver(9), 10, "limite")
    assert reserver(25)["prochain"] == 26
    reg().terminer(reserver(26), 27, "ok", resultat="preuve")
    assert reserver(35)["resultat"] == "preuve"
    assert reserver(100, "q")["etat"] == "attente"
    reg().quota("fetch_content", 1, 200)
    assert reserver(101, "q")["etat"] == "reserve"
    with pytest.raises(ValueError):
        reg().reserver("q", "site", "search", {"query": "a@b.com"}, 102)


def test_limite_et_incertitude(dossier):
    reg = Regulateur(dossier().store, "a")
    reg.quota("fetch_content", 25, 500)
    for i in range(20):
        op = reg.reserver(
            "a", "site", "fetch_content", {"url": f"https://atlas.example/{i}"}, i * 5
        )
        assert op["rang"] == i + 1
        reg.terminer(op, i * 5, "ok")
    assert (
        reg.reserver(
            "a", "site", "fetch_content", {"url": "https://atlas.example/autre"}, 110
        )["etat"]
        == "budget_atteint"
    )
    op = reg.reserver(
        "b", "site", "fetch_content", {"url": "https://atlas.example/autre"}, 110
    )
    reg.terminer(op, 111, "incertain")
    assert (
        reg.reserver(
            "b", "site", "fetch_content", {"url": "https://atlas.example/autre"}, 120
        )["etat"]
        == "examen"
    )


def test_reprise_et_cache():
    from enrich.prospection.collecte import ResearchInput
    from enrich.prospection.recherche import cache_entreprise, reprise
    from evaluation.prospection.catalogue import charger

    dossier = ResearchInput.model_validate(
        charger()["recherche", "reprise-url"].entree()["donnees"]
    )
    assert reprise(dossier, {}) == (
        "reprise",
        [("recrutement", "fetch_content", {"url": "https://tiers.example/offre"})],
    )
    source = {
        "entreprise": "e1",
        "type": "officiel",
        "consultation": "2026-12-16",
        "portee": "entreprise",
    }
    assert cache_entreprise(
        dossier,
        [
            source,
            source | {"portee": "personne"},
            source | {"entreprise": "e2"},
            source | {"consultation": "2025-12-15"},
        ],
    ) == [source]
