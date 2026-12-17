from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from enrich.prospection.api import Selection
from enrich.prospection.crm import projeter
from enrich.prospection.journal import Journal
from enrich.prospection.plan import Plan, creneau
from enrich.prospection.selection import choisir, modifier


def plan(plafond=5):
    return Plan(
        operation="p",
        version=0,
        expediteur="e",
        fuseau="Africa/Casablanca",
        jours=[3],
        plages=[{"debut": "10:00", "fin": "11:00"}],
        plafond=plafond,
    )


def test_plage():
    now = datetime(2026, 12, 16, 10, tzinfo=ZoneInfo("Africa/Casablanca"))
    assert creneau(plan(), now)
    assert not creneau(plan(), now.replace(hour=11))
    assert not creneau(plan(0), now)
    assert not creneau(plan().model_copy(update={"expediteur": ""}), now)
    with pytest.raises(ValueError):
        Plan.model_validate(dict(plan().model_dump(), jours=[8]))


def test_file(dossier):
    j = Journal(dossier().store)
    with j.store.transaction() as db:

        def commande(ids, v=0, action="selectionner"):
            return modifier(
                db,
                "w",
                "u",
                Selection(
                    operation="op",
                    action=action,
                    personnes=[{"id": i, "version": v} for i in ids],
                ),
            )["resultats"]

        commande(["z", "b", "a"])
        assert choisir(db, "w")["personne"] == "a"
        db.execute("UPDATE pr_selections SET date=NULL WHERE personne='a'")
        db.execute("UPDATE pr_selections SET date='2020-01-01' WHERE personne='z'")
        assert choisir(db, "w")["personne"] == "z"
        commande(["z"], 1, "retirer")
        assert choisir(db, "w")["personne"] == "b"
        assert commande(["z"], 2)[0]["generation"] == 2
        assert not commande(["z"], 1, "retirer")[0]["ok"]


def test_projection():
    fiche = {"id": "p", "version": 0, "statut": "Non sélectionné"}

    def perte(id, avant, apres):
        fiche.update(apres)
        raise TimeoutError()

    apres = {"version": 1, "statut": "Prêt à envoyer", "operation": "x"}
    assert projeter(lambda id: fiche.copy(), perte, "p", 0, "Non sélectionné", apres)
    assert not projeter(
        lambda id: fiche.copy(),
        perte,
        "p",
        0,
        "Non sélectionné",
        dict(apres, operation="y"),
    )
