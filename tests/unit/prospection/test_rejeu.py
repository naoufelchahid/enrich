import json
from pathlib import Path

import pytest

from evaluation.prospection.catalogue import charger
from evaluation.prospection.rejeu import isoler, public


@pytest.mark.parametrize(
    "role", ["writer", "reviewer", "angle", "persona", "recherche"]
)
def test_noeud(role):
    base = Path("graphs/prospection-individuelle")
    g, r = isoler(base, role)
    assert set(r["nodes"]) == {role, "sortie_" + role}
    assert (
        r["nodes"][role]
        == json.loads((base / "runtime.json").read_text())["nodes"][role]
    )
    assert list(g["initialInput"]["fields"]) == ["in_" + role]
    assert g["root"]["children"][0]["worker"] == role + ".agent@1"
    for c in charger().values():
        if c.role == role:
            assert set(public(c)) == {
                "role",
                "id",
                "fixture",
                "allowed_tools",
                "mock_tools",
                "tool_binding",
            }
            assert public(c)["fixture"] == c.fixture


def test_double():
    from evaluation.prospection.doubles import repondre

    for c in charger().values():
        if c.role in ("writer", "reviewer", "persona", "angle", "recherche"):
            entree = c.entree()
            from enrich.prospection.classement import classer_angles
            from evaluation.prospection.collecte import preparer

            sim = (preparer(c) if c.role in ("recherche", "persona") else c).simulation(
                classer_angles
            )
            sortie = repondre(entree, sim)
            assert entree == c.entree() and isinstance(sim.appels, list)
            assert sortie["parcours_id"] == entree["parcours_id"]


@pytest.mark.parametrize(
    "nom", ["contexte", "decision-incomplete", "priorite-contexte", "persona-decision"]
)
def test_lecture_examen(nom):
    from evaluation.prospection.doubles import repondre
    from evaluation.prospection.evaluate import lire

    c = charger()["reviewer", nom]
    sortie = repondre(c.entree(), c.simulation())
    trace = {"entree": c.entree(), "sortie": sortie, "version": "test", "appels": []}
    assert lire(c, trace)["criteres"]["contrat de rédaction"] == "reussite"
    sortie["resultat"]["verdict"] = "accepted"
    assert lire(c, trace)["criteres"]["contrat de rédaction"] == "echec"


def test_masquage_et_gel(tmp_path):
    import csv

    from evaluation.prospection.doubles import repondre
    from evaluation.prospection.lecture import preparer

    rep = tmp_path / "writer"
    rep.mkdir()
    for c in charger().values():
        if c.role == "writer" and c.id.endswith(("-A", "-B", "-C")):
            t = {"entree": c.entree(), "sortie": repondre(c.entree(), c.simulation())}
            (rep / (c.id + ".json")).write_text(json.dumps(t))
    dest = tmp_path / "lecture"
    preparer(tmp_path, dest)
    series = []
    for i in (1, 2):

        def lire(n, i=i):
            return list(
                csv.DictReader(
                    (dest / f"lecteur-{i}" / n)
                    .read_text(encoding="utf-8-sig")
                    .splitlines(keepends=True),
                    delimiter=";",
                )
            )

        corps = lire("1-corps.csv")
        questions = lire("2-demandes.csv")
        assert len(corps) == len(questions) == 12
        assert all("?" not in x["Corps"] and not x["Bénéfice"] for x in corps)
        assert all(x["Demande"].count("?") == 1 for x in questions)
        assert [x["Code"] for x in corps] == [x["Code"] for x in questions]
        series.append([x["Corps"] for x in corps])
    assert series[0] != series[1]
    with pytest.raises(FileExistsError):
        preparer(tmp_path, dest)


def test_preuves_lectures():
    from evaluation.prospection.collecte import cas_collecte
    from evaluation.prospection.doubles import repondre

    for c in cas_collecte():
        if c.role != "recherche" or c.id == "correction-format":
            continue
        sim = c.simulation()
        r = repondre(c.entree(), sim)["resultat"]
        for appel in sim.appels:
            if appel["tool"] == "fetch_content":
                assert any(
                    s["url"] == appel["arguments"]["url"] and s["type"] == "tiers"
                    for s in r["sources"]
                )
        assert all("envoyez" not in s["extrait"] for s in r["sources"])
        if not r["sources"]:
            assert r["informations_manquantes"]


def test_integrite_des_archives():
    from enrich.prospection.classement import classer_angles
    from evaluation.prospection.catalogue import CATALOGUE
    from evaluation.prospection.collecte import preparer
    from evaluation.prospection.doubles import repondre

    base = CATALOGUE.parents[1] / "preuves"
    catalogue = charger()
    bilans = list(
        map(json.loads, (base / "recette-cas.jsonl").read_text().splitlines())
    )
    assert len(bilans) == len(catalogue) == 194
    assert {(r["role"], r["id"]) for r in bilans} == set(catalogue)
    sessions = set()
    runs = set()
    for bilan in bilans:
        role, nom = bilan["role"], bilan["id"]
        c = catalogue[role, nom]
        t = json.loads((base / "recette-roles" / role / (nom + ".json")).read_text())
        assert t["entree"] == c.entree()
        assert bilan["avis"] == t["avis"] and bilan["version"] == t["version"]
        assert set(c.prive["evaluation_criteria"]) == set(t["avis"])
        for run in t["runs"]:
            assert run and run not in runs
            runs.add(run)
        if role == "sender":
            continue
        assert t["session"] and t["session"] not in sessions
        sessions.add(t["session"])
        assert t["isolation"] == {
            "reseau_externe": False,
            "configuration_personnelle": False,
        }
        assert not set(t["outils_exposes"]) - {"message_user"}
        sim = (preparer(c) if role in ("persona", "recherche") else c).simulation(
            classer_angles
        )
        assert repondre(c.entree(), sim) == t["sortie"], nom
        assert t["appels"] == sim.appels
    assert len(sessions) == 165 and len(runs) == 209


def test_isolation_de_la_trace():
    from evaluation.prospection.rejeu import isolation

    tours = [{"session": "s1", "tools": ["message_user"]}]
    limites = {"reseau_externe": False, "configuration_personnelle": False}
    assert isolation(tours, limites)["session"] == "s1"
    for autre in (tours[0], {"session": "s2", "tools": ["shell"]}):
        with pytest.raises(ValueError):
            isolation([*tours, autre], limites)
    with pytest.raises(ValueError):
        isolation(tours, limites | {"reseau_externe": True})
