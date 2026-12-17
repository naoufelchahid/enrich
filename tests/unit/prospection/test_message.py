import pytest

from enrich.prospection.journal import Conflit
from enrich.prospection.message import assembler, empreinte, relecture
from enrich.prospection.redaction import ReviewerResult, WriterInput, WriterResult
from evaluation.prospection.reviewer import cas_reviewer
from evaluation.prospection.writer import cas_writer, masquer
from tests.unit.prospection.test_modeles_recherche import exemple


def contexte():
    return WriterInput.model_validate(
        next(c.fixture["donnees"] for c in cas_writer() if c.id == "charges-A")
    )


def test_modeles():
    assert len(cas_writer()) == 42 and len(cas_reviewer()) == 37
    ReviewerResult.model_validate(exemple("reviewer"))
    for role, modele in [("writer", WriterResult), ("reviewer", ReviewerResult)]:
        with pytest.raises(ValueError):
            modele.model_validate(dict(exemple(role), score=10))


@pytest.mark.parametrize("taille", [119, 120, 121])
def test_forme(taille):
    ctx = contexte()
    w = exemple("writer")
    w["tracabilite"]["variante_utilisee"] = ctx.brief_commercial.variante_retenue
    w["email"]["corps"] = "Bonjour " + "mot " * (taille - 2) + "Pourquoi?"
    w["structure_commerciale"]["appel_action"] = "Pourquoi?"
    m, obs = assembler(
        ctx,
        WriterResult.model_validate(w),
        "p",
        1,
        "a@example.org",
        "Samir Idrissi",
        "reviewer-v1",
    )
    assert bool(obs) == (taille > 120)
    if obs:
        return
    assert m["corps"].count("Samir Idrissi") == 1
    r = relecture(ctx, m).model_dump()
    assert not set(w).difference({"email"}).intersection(r)
    assert "Pourquoi" not in masquer(w)
    for k in (
        "objet",
        "cible",
        "corps",
        "signature",
        "profil",
        "prompt",
        "expediteur",
        "revision",
        "version",
        "mode",
        "parcours",
    ):
        assert empreinte(dict(m, **{k: "mutation"})) != m["empreinte"]


@pytest.mark.parametrize(
    "corps", ["Deux ? Questions ?", "Bonjour Samir Idrissi. Qui ?", "Aucune demande."]
)
def test_formes_refusees(corps):
    ctx = contexte()
    w = exemple("writer")
    w["email"]["corps"] = corps
    w["structure_commerciale"]["appel_action"] = corps.split(" ")[-1]
    w["tracabilite"]["variante_utilisee"] = ctx.brief_commercial.variante_retenue
    m, obs = assembler(
        ctx,
        WriterResult.model_validate(w),
        "p",
        1,
        "a@example.org",
        "Samir Idrissi",
        "reviewer-v1",
    )
    assert obs
    with pytest.raises(Conflit):
        relecture(ctx, m)


def test_orientation():
    ctx = WriterInput.model_validate(
        next(c.fixture["donnees"] for c in cas_writer() if c.id == "standard")
    )
    w = exemple("writer")
    w["email"].update(
        destinataire_id=ctx.destinataire_id,
        mode=ctx.mode,
        objet="Demandes de devis",
        corps="Bonjour, je cherche Mme Amrani pour les demandes de devis. Qui contacter ?",
    )
    w["structure_commerciale"] = {
        k: "Qui contacter ?" if k == "appel_action" else None
        for k in w["structure_commerciale"]
    }
    w["personnalisation"].update(
        niveau_personnalisation=None,
        registre_utilise=None,
        elements_personnalisation=["Mme Amrani", "demandes de devis"],
        hypotheses_utilisees=[],
        preuves_utilisees=["s1", "s2"],
    )
    w["tracabilite"].update(angle_retenu=None, variante_utilisee=None)
    m, obs = assembler(
        ctx,
        WriterResult.model_validate(w),
        "p",
        1,
        "contact@atlas.example",
        "Samir Idrissi",
        "reviewer-v1",
    )
    assert not obs and relecture(ctx, m).brief_commercial is None
    w["structure_commerciale"]["proposition_valeur"] = "Offre"
    with pytest.raises(ValueError):
        WriterResult.model_validate(w)


def test_couverture_briefs():
    cas = cas_writer()
    b = [c.fixture["donnees"] for c in cas if c.id.startswith("direction-b-")]
    assert len(b) == 4
    assert all(
        {k: v for k, v in d.items() if k != "brief_commercial"}
        == {k: v for k, v in b[0].items() if k != "brief_commercial"}
        for d in b
    )
    for angle in ("capacite", "ventes", "charges", "valeur"):
        for niveau in "ABC":
            d = WriterInput.model_validate(
                next(c.fixture["donnees"] for c in cas if c.id == angle + "-" + niveau)
            )
            assert d.brief_commercial.niveau_personnalisation == niveau
            assert d.brief_commercial.angle_retenu == angle
            assert (
                d.brief_commercial.directives.type_appel_action
                in {
                    "A": ["presentation", "echange"],
                    "B": ["pertinence"],
                    "C": ["orientation"],
                }[niveau]
            )
