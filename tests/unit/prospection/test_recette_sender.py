"""La trace relue ne vaut que pour la séquence et les réponses observées."""

import json

from evaluation.prospection.catalogue import CATALOGUE
from evaluation.prospection.evaluate import lire
from evaluation.prospection.rejouer_sender import tour
from evaluation.prospection.sender import cas_sender


def test_traces_sender():
    racine = CATALOGUE.parents[1] / "preuves/recette-sender"
    rapports = {
        r["id"]: r
        for r in map(json.loads, (racine / "resultats.jsonl").read_text().splitlines())
    }
    runs = set()
    cas = cas_sender()
    assert len(rapports) == len(cas) == 29
    for c in cas:
        trace = json.loads((racine / "sender" / (c.id + ".json")).read_text())
        reponses = []
        for appel in trace["appels"]:
            assert appel["arguments"] == tour(c.entree(), reponses), c.id
            reponses.append(appel["resultat"])
        assert trace["sortie"] == tour(c.entree(), reponses), c.id
        assert len(trace["runs"]) == len(reponses) + 1
        for run in trace["runs"]:
            assert run and run not in runs
            runs.add(run)
        assert lire(c, trace) == rapports[c.id]
        assert rapports[c.id]["statut"] == "reussite"
        assert lire(c, dict(trace, avis={}))["statut"] == "incomplet"
