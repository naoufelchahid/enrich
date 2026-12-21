import runpy
from itertools import permutations

import pytest

from enrich.prospection.classement import classer_angles


def test_egalite():
    choisir = runpy.run_path(
        "archives/2026-12-21/specs/003-prospection-ia/skills/enrich-angle/scripts/score.py"
    )["choisir"]
    candidats = [
        {"angle": a, "tache": a, "appui": 2, "lien": 2, "hypotheses": []}
        for a in ("ventes", "charges", "valeur", "capacite")
    ]
    for liste in permutations(candidats):
        c = [*liste, liste[0]]
        r = classer_angles(c, parcours_id="p")
        assert r["gagnant"] == choisir(c, parcours_id="p")
        assert len(r["finalistes"]) == 4 and r["methode"] == "empreinte"


@pytest.mark.parametrize(
    "patch",
    [
        {"lien": 0},
        {"appui": 0},
        {"besoin_ia": "deja_couvert"},
        {"pertinence_poste": "incompatible"},
    ],
)
def test_exclusion(patch):
    c = {"angle": "ventes", "tache": "Vente", "appui": 1, "lien": 1, "hypotheses": []}
    assert classer_angles([c | patch], parcours_id="p")["exclusions"]
    with pytest.raises(ValueError):
        classer_angles([c | {"appui": True}], parcours_id="p")
