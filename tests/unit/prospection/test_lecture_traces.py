from evaluation.prospection.catalogue import Cas
from evaluation.prospection.evaluate import lire


def test_exact():
    c = Cas(
        "sender",
        "x",
        {"role": "sender", "revision": 1, "parcours_id": "a"},
        {
            "expected_calls": ["depart_controle.rapprocher"],
            "allowed_tools": ["depart_controle"],
            "call_references": {"revision": 1},
            "expected_fields": {"resultat.ok": True},
            "expected_counts": {"resultat.liste": 1},
            "evaluation_criteria": ["preuve"],
        },
    )
    t = {
        "entree": c.entree(),
        "sortie": dict(**c.entree(), resultat={"ok": True, "liste": [1]}),
        "appels": [
            {
                "tool": "depart_controle",
                "arguments": {"operation": "rapprocher", "revision": 1},
                "resultat": {},
            }
        ],
        "version": "v1",
    }
    assert lire(c, t)["statut"] == "incomplet"
    t["avis"] = {
        "preuve": {"conforme": True, "passage": "texte", "justification": "raison"}
    }
    assert lire(c, t)["statut"] == "reussite"
    t["sortie"]["resultat"]["ok"] = 1
    assert lire(c, t)["statut"] == "echec"
    t["sortie"]["resultat"]["ok"] = True
    t["appels"][0]["arguments"]["revision"] = 2
    assert lire(c, t)["statut"] == "echec"
    t["appels"] = []
    assert lire(c, t)["statut"] == "echec"


def test_arguments_et_effets():
    c = Cas(
        "recherche",
        "x",
        {"role": "recherche", "revision": 1, "parcours_id": "a"},
        {
            "allowed_tools": ["search"],
            "expected_fields": {},
            "evaluation_criteria": [],
            "mock_tools": [
                {"tool": "search", "match": {"etape": "presse"}, "response": []}
            ],
        },
    )
    t = {
        "entree": c.entree(),
        "sortie": c.entree(),
        "appels": [{"tool": "search", "arguments": {"etape": "autre"}, "resultat": []}],
        "version": "v1",
    }
    assert lire(c, t)["statut"] == "incomplet"
    t["appels"][0]["arguments"]["etape"] = "presse"
    assert lire(c, t)["statut"] == "reussite"
    t["appels"][0]["resultat"] = ["inventé"]
    assert lire(c, t)["statut"] == "echec"


def test_lecture_sonde(tmp_path):
    import json

    from evaluation.prospection.evaluate import lire_sonde

    path = tmp_path / "tours.jsonl"
    path.write_text('{"turn":1,"session":"s","tools":[]}\n')
    (tmp_path / "trace.ndjson").write_text(
        json.dumps({"status": {"terminalResult": {"status": "succeeded"}}})
    )
    (tmp_path / "isolation.json").write_text(
        '{"reseau_externe":false,"configuration_personnelle":false}'
    )
    assert lire_sonde(tmp_path)["tours_natifs"] == 1
    path.write_text(path.read_text() + '{"turn":2,"session":"s","tools":["shell"]}\n')
    import pytest

    with pytest.raises(PermissionError):
        lire_sonde(tmp_path)


def test_catalogue_explicite_ne_se_limite_pas_a_la_sonde(tmp_path, monkeypatch, capsys):
    import json

    from evaluation.prospection.evaluate import CATALOGUE, main

    (tmp_path / "trace.ndjson").write_text("{}")
    monkeypatch.setattr(
        "sys.argv",
        ["evaluate", "--traces", str(tmp_path), "--catalogue", str(CATALOGUE)],
    )
    assert main() == 1
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len({(r["role"], r["id"]) for r in rows}) == len(rows) == 194
    assert all(r["statut"] == "incomplet" for r in rows)
