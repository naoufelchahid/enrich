from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from enrich.prospection.api import Selection
from enrich.prospection.capacite import disponible
from enrich.prospection.fournisseur import Confirmation
from enrich.prospection.historique import Thunderbird
from enrich.prospection.journal import Conflit, Journal
from enrich.prospection.pilotage import prendre, retour, transmettre
from enrich.prospection.plan import enregistrer
from enrich.prospection.reprise import enregistrer as resultat
from enrich.prospection.selection import modifier
from enrich.prospection.verification import Controle
from tests.unit.prospection.test_file import plan

now = datetime(2026, 12, 16, 10, tzinfo=ZoneInfo("Africa/Casablanca"))


def preparer(dossier, n=1, plafond=5):
    j = Journal(dossier().store)
    with j.store.transaction() as db:
        enregistrer(db, "w", plan(plafond))
        if not n:
            return j
        modifier(
            db,
            "w",
            "u",
            Selection(
                operation="op",
                action="selectionner",
                personnes=[{"id": str(i).zfill(3), "version": 0} for i in range(n)],
            ),
        )
    return j


def personne(s):
    cle = f"p{int(s['personne']) % 80}@example.org"
    return {
        "id": s["personne"],
        "entreprise": "e",
        "adresse": " " + cle.upper() + " ",
        "version": s["version"],
        "statut": "Prêt à envoyer",
        "preuve": Controle(cle, 1, 1, ["ok"]),
        "eligible": True,
    }


h = Thunderbird(
    {"envoyes"},
    lambda: {"envoyes"},
    lambda d, o: {"version": 1, "messages": [], "hasMore": False, "truncated": False},
)


def suivant(j, lire=personne):
    return prendre(j, "w", now, lire, h, ())


def test_concurrence(dossier):
    j = preparer(dossier, 2)
    with ThreadPoolExecutor(2) as pool:
        refs = list(pool.map(lambda _: suivant(j), range(2)))
    assert sum(bool(r) for r in refs) == 1
    r = j.active()
    with j.store.transaction() as db:
        modifier(
            db,
            "w",
            "u",
            Selection(
                operation="r", action="retirer", personnes=[{"id": "000", "version": 1}]
            ),
        )
    with pytest.raises(Conflit):
        transmettre(j, r, lambda p: True)
    assert suivant(j) is None


@pytest.mark.parametrize("valeur", [None, Controle("autre@example.org", 1, 1, ["ok"])])
def test_preuve(dossier, valeur):
    j = preparer(dossier)
    r = suivant(j, lambda s: dict(personne(s), preuve=valeur))
    with pytest.raises(Conflit):
        transmettre(j, r, lambda p: True)


def test_zero(dossier):
    assert suivant(preparer(dossier, plafond=0)) is None


def test_cent(dossier):
    j = preparer(dossier, 100, 100)
    ops = set()
    for i in range(100):
        ref = suivant(j)
        assert ref
        if i < 80:
            req = transmettre(j, ref, lambda p: True)
            assert req["personne_id"] == str(i).zfill(3)
            with j.store.transaction() as db:
                assert db.execute(
                    "SELECT controle FROM pr_cibles WHERE parcours=?", (ref.id,)
                ).fetchone()[0]
                db.execute(
                    "INSERT INTO pr_tentatives(id,parcours,jour,engagement,cible,controles,verification) SELECT id,id,'2026-12-16',1,cible,'{}','{}' FROM pr_parcours WHERE id=?",
                    (ref.id,),
                )
                etape = "refuse" if i == 1 else "accepte"
                resultat(
                    db,
                    ref.id,
                    etape,
                    "Retour simulé",
                    confirmation=Confirmation(
                        ref.id,
                        etape,
                        "r" + str(i),
                        "Retour simulé",
                        "destinataire" if i == 1 else None,
                    ),
                )
        else:
            with pytest.raises(Conflit):
                transmettre(j, ref, lambda p: True)
        if i == 0:
            with pytest.raises(Conflit):
                retour(j, ref, "synchroniser", ops.__contains__, lambda e: None)
            assert not suivant(j)
        for n in ["synchroniser", "confirmer", "liberer"]:
            retour(j, ref, n, ops.__contains__, lambda e: ops.add(e["operation"]))
    with Journal(j.store).store.transaction() as db:
        assert disponible(db, "2026-12-16", 100) == 20
    assert len(ops) == 100 and not suivant(j)


def test_solde_repris(dossier):
    from enrich.prospection.reprise import confirmer

    j = preparer(dossier)
    r = suivant(j)
    with j.store.transaction() as db:
        for i in range(3):
            db.execute(
                """INSERT INTO pr_tentatives(id,parcours,jour,engagement,cible,correlation) VALUES(?,?,'2026-12-16',?,?,?)""",
                (
                    str(i),
                    r.id if i == 1 else "autre" + str(i),
                    int(i != 1),
                    "a" + str(i),
                    str(i),
                ),
            )
        assert disponible(db, "2026-12-16", 5) == 2
        assert disponible(db, "2026-12-17", 5) == 5
        db.execute("UPDATE pr_tentatives SET engagement=1 WHERE id='1'")
    for _ in range(2):
        confirmer(
            Journal(j.store),
            "1",
            Confirmation("1", "refuse", "ref", "Refus tardif", "expediteur"),
        )
    with j.store.transaction() as db:
        assert disponible(db, "2026-12-16", 5) == 2


@pytest.mark.parametrize(
    "cle,eligible", [("a@atlas.ma", False), ("b@www.interdit.ma", True)]
)
def test_interdit(dossier, cle, eligible):
    j = preparer(dossier)
    r = prendre(
        j,
        "w",
        now,
        lambda s: dict(
            personne(s),
            adresse=cle,
            preuve=Controle(cle, 1, 1, ["ok"]),
            eligible=eligible,
        ),
        h,
        ("interdit.ma",),
    )
    with pytest.raises(Conflit):
        transmettre(j, r, lambda p: True)


def test_pas_de_selection_directe(dossier):
    j = preparer(dossier, 0)
    assert suivant(j) is None
    j = preparer(dossier)
    r = suivant(j, lambda s: dict(personne(s), version=42))
    with pytest.raises(Conflit):
        transmettre(j, r, lambda p: True)


def test_desinscription_en_file(dossier):
    from enrich.prospection.journal import desinscrire

    j = preparer(dossier, 2)
    desinscrire(j, personne="000")
    ref = suivant(j)
    with j.store.transaction() as db:
        assert (
            db.execute(
                "SELECT etape FROM pr_parcours WHERE id=?", (ref.id,)
            ).fetchone()[0]
            == "bloque"
        )
    for n in ["synchroniser", "confirmer", "liberer"]:
        retour(j, ref, n, lambda op: True, lambda e: None)
    assert transmettre(j, suivant(j), lambda p: True)["personne_id"] == "001"
