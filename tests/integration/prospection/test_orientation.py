import pytest

from enrich.prospection.cibles import arbitrer
from enrich.prospection.consolidation import Plan
from enrich.prospection.journal import Conflit, Journal
from enrich.prospection.verification import Controle, verifier_standard


@pytest.mark.parametrize(
    "valeurs,etat",
    [
        (["ok"], "ok"),
        (["invalid"], "bloque"),
        (["catch_all"], "examen"),
        (["ok", "invalid"], "examen"),
        (None, "examen"),
        (["unknown"], "examen"),
    ],
)
def test_standard(dossier, valeurs, etat):
    j = Journal(dossier().store)
    ref = j.reserver("p", "w", "d2", "s", "e", 1)
    c = arbitrer(
        j,
        ref,
        Plan(ref, [], [], False),
        "a@example.org",
        None,
        lambda a: True,
        1,
        depart="ailleurs",
        standards=["info@example.org"],
    )
    with j.store.transaction() as db:
        assert db.execute("select controle from pr_cibles").fetchone()[0] is None

    def lire(a, r):
        if valeurs is None:
            raise OSError()
        return Controle(a, r, 1, valeurs)

    assert verifier_standard(j, c.ref, lire, 1) == etat
    if etat != "ok":
        with pytest.raises(Conflit):
            verifier_standard(Journal(j.store), c.ref, lire, 1)
    else:
        assert verifier_standard(j, c.ref, lire, 2) == "examen"


def test_fin(dossier):
    j = Journal(dossier().store)
    ref = j.reserver("p", "w", "d2", "s", "e", 1)
    c = arbitrer(
        j,
        ref,
        Plan(ref, [], [], False),
        "a@example.org",
        None,
        lambda a: True,
        1,
        depart="fin",
        standards=["info@example.org"],
    )
    assert c.etat == "examen" and c.cle is None


from enrich.prospection.journal import desinscrire
from enrich.prospection.redaction import WriterInput
from evaluation.prospection.writer import cas_writer
from tests.integration.prospection.test_depart import Banc
from tests.integration.prospection.test_revue import activer, ouvrir, sortie, traiter
from tests.unit.prospection.test_modeles_recherche import exemple


def boite(dossier):
    b = Banc(dossier().store)
    b.j = Journal(dossier().store)
    activer(b.j, {"version": "v1"})
    r = b.j.reserver("p", "w", "d2", "s", "e", 1)
    b.ref = arbitrer(
        b.j,
        r,
        Plan(r, [], [], False),
        "a@example.org",
        None,
        lambda a: True,
        1,
        depart="ailleurs",
        standards=["info@example.org"],
    ).ref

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

    ouvrir(b.j, b.ref, ctx, "Samir Idrissi", "reviewer-v1")
    e = traiter(b.j, b.ref, "writer", 1, sortie(b.ref, "writer", w))["entree"]
    result = exemple("reviewer")
    result.update(
        version=1,
        empreinte=e["empreinte"],
        mode=ctx.mode,
        destinataire_id=ctx.destinataire_id,
        niveau_personnalisation=None,
        angle_controle=None,
        verdict="accepted",
        corrections=[],
        motif="Conforme",
    )
    for k in ("lecture_destinataire", "lecture_commerciale", "controle_redactionnel"):
        for nom, c in result[k].items():
            c["evaluation"] = (
                "non_applicable"
                if k == "lecture_commerciale" or nom == "conformite_personnalisation"
                else "conforme"
            )
    b.token = traiter(b.j, b.ref, "reviewer", 1, sortie(b.ref, "reviewer", result))[
        "validation_id"
    ]
    return b


@pytest.mark.parametrize("ordre", ["avant", "apres", "aucun"])
def test_orientation_validee(dossier, ordre):
    b = boite(dossier)
    with pytest.raises(Conflit):
        b.appel()
    service = b.service()
    service.verificateur = lambda a, r: Controle(a, r, int(b.now.timestamp()), ["ok"])
    assert service.depart_controle("verifier_standard", "p", 2, b.token, "t1") == "ok"
    if ordre == "avant":

        def verifier(m):
            if b.solde() == 4:
                desinscrire(Journal(b.j.store), personne="d2")
            return b.plan

        b.lire = verifier
    if ordre == "apres":

        def envoyer(k, m):
            desinscrire(Journal(b.j.store), personne="d2")
            return b.envoyer(k, m)

        b.lancer = envoyer
    r = b.appel()
    assert r.issue == ("bloque" if ordre == "avant" else "accepte")
    assert len(b.appels) == int(ordre != "avant")
    if b.appels:
        assert b.appels[0][1]["cible"] == "info@example.org"


@pytest.mark.parametrize(
    "options,admis",
    [([], True), (["info@atlas.ma", "a@atlas.ma"], True), (["info@atlas.ma"], False)],
)
def test_standard_absente_ambigue_exclue(dossier, options, admis):
    j = Journal(dossier().store)
    r = j.reserver("p", "w", "a", "s", "e", 1)
    c = arbitrer(
        j,
        r,
        Plan(r, [], [], False),
        "a@atlas.ma",
        None,
        lambda a: admis,
        1,
        depart="ailleurs",
        standards=options,
    )
    assert c.etat == ("examen" if admis else "bloque")
    with j.store.transaction() as db:
        assert db.execute("SELECT COUNT(*) FROM pr_messages").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM pr_tentatives").fetchone()[0] == 0


def test_boite_partagee(dossier):
    from enrich.prospection.reports import synchroniser

    b = boite(dossier)
    s = b.service()
    s.verificateur = lambda a, r: Controle(a, r, int(b.now.timestamp()), ["ok"])
    assert s.depart_controle("verifier_standard", "p", 2, b.token, "t1") == "ok"
    assert b.appel().issue == "accepte"
    ops = {}
    assert synchroniser(b.j, "p", ops.get, lambda e: ops.update({e["operation"]: True}))
    b.j.liberer(b.ref)
    r = b.j.reserver("p2", "w", "autre", "s2", "e", 1)
    c = arbitrer(
        b.j,
        r,
        Plan(r, [], [], False),
        "autre@example.org",
        None,
        lambda a: True,
        1,
        depart="ailleurs",
        standards=["info@example.org"],
    )
    assert c.cle is None and len(b.appels) == 1


def test_initial_incomplet(dossier):
    from enrich.prospection.historique import Thunderbird

    j = Journal(dossier().store)
    ref = j.reserver("p", "w", "d", "s", "e", 1)
    h = Thunderbird({"ancien", "courant"}, lambda: {"courant"}, None)
    c = arbitrer(
        j,
        ref,
        Plan(ref, [], [], False),
        "a@atlas.ma",
        None,
        lambda a: True,
        1,
        historique=h,
        interdits=(),
    )
    assert c.etat == "examen"
