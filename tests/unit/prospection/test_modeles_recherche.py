import json
import re
from pathlib import Path

import pytest

from enrich.prospection.collecte import (
    PersonaInput,
    PersonaResult,
    ResearchInput,
    ResearchResult,
)
from enrich.prospection.decision import DecisionInput, DecisionResult, verifier_decision
from evaluation.prospection.catalogue import charger


def exemple(role):
    texte = Path(f"archives/2026-12-21/specs/003-prospection-ia/prompts/{role}.md").read_text()
    return json.loads(re.findall(r"```json\s*(.*?)```", texte, re.DOTALL)[-1])


@pytest.mark.parametrize(
    "role,modele",
    [("recherche", ResearchInput), ("persona", PersonaInput), ("angle", DecisionInput)],
)
def test_entrees(role, modele):
    for (r, id), cas in charger().items():
        if role == r and id != "correction-format":
            modele.model_validate(cas.entree()["donnees"])


def test_recherche():
    r = exemple("recherche")
    ResearchResult.model_validate(r)
    for patch in (
        {"issue": None},
        {"sources": []},
        {"identite_confirmee": {**r["identite_confirmee"], "valeur": 1}},
    ):
        with pytest.raises(ValueError):
            ResearchResult.model_validate(r | patch)


def test_persona():
    p = exemple("persona")
    PersonaResult.model_validate(p)
    for patch in (
        {"divergence": True},
        {"fonction_actuelle": None},
        {"publications": "consultees"},
    ):
        with pytest.raises(ValueError):
            PersonaResult.model_validate(p | patch)


def test_decision():
    r = exemple("angle")
    DecisionResult.model_validate(r)
    r["dossier_justification"]["evaluations"].pop()
    with pytest.raises(ValueError):
        DecisionResult.model_validate(r)
    entree = DecisionInput.model_validate(
        charger()["angle", "orientation"].entree()["donnees"]
    )
    o = {
        "issue": "orientation",
        "nom_recherche": "Amine B.",
        "sujet_metier": "demandes de devis",
        "references_sources": ["s1"],
        "version_profil_commercial": "v1",
    }
    assert verifier_decision("p", entree, DecisionResult.model_validate(o)) == o
    for k in ("brief_commercial", "evaluations", "angle"):
        with pytest.raises(ValueError):
            DecisionResult.model_validate(o | {k: None})


def test_decision_verifiee_et_variantes():
    from evaluation.prospection.decision import normaliser

    for v in ({}, {"outils_identifies": None}, {"outils_identifies": "inconnu"}):
        assert normaliser(v)["outils_identifies"] == []
    raw = exemple("angle")
    d = charger()["angle", "comparaison-capacite-reference"].entree()["donnees"]
    d["sources"] = [dict(d["sources"][0], id=k) for k in ("s1", "s2", "e1")]
    entree = DecisionInput.model_validate(d)
    assert (
        verifier_decision("p", entree, DecisionResult.model_validate(raw))
        == raw["brief_commercial"]
    )
    raw["dossier_justification"]["decision"]["score_retenu"] = 1
    with pytest.raises(ValueError):
        verifier_decision("p", entree, DecisionResult.model_validate(raw))


def test_groupes_evaluation():
    from copy import deepcopy

    from evaluation.prospection.collecte import cas_collecte
    from evaluation.prospection.decision import cas_decision, comparer

    cas = cas_collecte()
    assert len(cas) == 52
    for c in cas:
        assert "expected_calls" in c.prive
        if c.id in {"homonyme", "parti", "identite-sans-rattachement"}:
            assert all(
                m.get("match", {}).get("section") != "posts"
                for m in c.prive["mock_tools"]
            )
    assert len(cas_decision()) == 34
    groupes = {
        c.id: deepcopy(exemple("angle"))
        for c in cas_decision()
        if c.id.startswith("comparaison-")
    }
    groupes["comparaison-couverture"]["dossier_justification"]["evaluations"][0].update(
        besoin_ia="deja_couvert", admissible=False
    )
    comparer(groupes)
    groupes["comparaison-valeur-sans-outils"]["dossier_justification"]["evaluations"][
        0
    ]["appui"] = 0
    with pytest.raises(ValueError):
        comparer(groupes)
