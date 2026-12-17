import pytest

from enrich.prospection import etapes
from enrich.prospection.journal import Conflit, Journal
from enrich.worker import reveiller
from enrich.zeroshot import verifier_noeuds


def test_perte(dossier):
    d = dossier()
    j = Journal(d.store)
    r = j.reserver("a", "w", "p", "s", "e", 1)
    k = etapes.preparer(j, r, "pilote", "op", {})
    d.transport.submit.side_effect = TimeoutError
    d.transport.lookup.side_effect = [None, "run"]
    assert reveiller(j, r, k, d.transport) is None
    assert reveiller(j, r, k, d.transport) is None
    assert reveiller(j, r, k, d.transport) == "run"
    d.transport.submit.assert_called_once()
    with pytest.raises(Conflit):
        etapes.retour(
            j,
            r,
            k,
            "run",
            {
                "parcours_id": "a",
                "revision": 2,
                "personne_id": "p",
                "selection_id": "s",
                "cle": k,
            },
        )


def test_liaisons():
    verifier_noeuds(
        {"writer": {"kind": "agent"}, "pre": {"kind": "script", "command": ["true"]}}
    )
    with pytest.raises(ValueError):
        verifier_noeuds({"writer": {"kind": "agent", "command": ["false"]}})


def test_transport_ferme_sans_isolation(tmp_path):
    from pathlib import Path
    from unittest.mock import Mock

    from enrich.zeroshot import TransportGraphe

    moteur = Mock()
    root = Path("tests/fixtures/prospection")
    t = TransportGraphe(moteur, root / "graph.json", root / "runtime.json", tmp_path)
    with pytest.raises(PermissionError):
        t.submit("a", {})
    moteur.command.assert_not_called()


def test_reveil_deux_graphes(dossier):
    from enrich.worker import reprendre_graphes

    d = dossier()
    j = Journal(d.store)
    r = j.reserver("a", "w", "p", "s", "e", 1)
    for n in ("individuel", "pilotage"):
        cle = etapes.preparer(j, r, n, "op", {})
        d.transport.submit.return_value = "run"
        d.transport.observe.side_effect = [
            None,
            {
                "parcours_id": "a",
                "revision": 1,
                "personne_id": "p",
                "selection_id": "s",
                "cle": cle,
                "duree": 1,
                "references": [],
            },
        ]
        for _ in range(2):
            reprendre_graphes(Journal(d.store), {n: d.transport}, 0)
        assert etapes.lire(j, r, cle)
    assert d.transport.submit.call_count == 2
