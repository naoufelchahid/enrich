from datetime import timedelta

import pytest

from enrich.prospection.journal import Conflit
from enrich.prospection.reports import dernier, synchroniser
from enrich.prospection.ressources import activer, resoudre, retirer
from tests.integration.prospection.test_depart import Banc, Confirmation


def test_delais(dossier):
    b = Banc(dossier().store)

    def panne(a):
        raise TimeoutError()

    b.absent = panne
    for i, minutes in enumerate([0, 5, 15, 60]):
        b.now += timedelta(minutes=minutes)
        assert b.appel(str(i)).issue == ("attente" if i < 3 else "suspendu")
        assert b.solde() == 5
        with b.j.store.transaction() as db:
            assert db.execute("select technique from pr_parcours").fetchone()[0] == i
    assert not b.appels and b.now.strftime("%H:%M") == "11:20"


def test_perte(dossier):
    b = Banc(dossier().store)

    def perte(k, m):
        b.envoyer(k, m)
        raise TimeoutError()

    b.lancer = perte
    assert b.appel().issue == "incertain"
    b.now += timedelta(days=1)
    assert b.appel().suite == "rapprocher"
    b.chercher = lambda k: Confirmation(k, "accepte", "ref", "Acceptation confirmée")
    assert b.appel(op="rapprocher").reference_fournisseur == "ref"
    assert b.solde() == 4 and len(b.appels) == 1
    ops = {}

    def perdu(e):
        ops[e["operation"]] = True
        raise TimeoutError()

    synchroniser(b.j, "p", ops.get, perdu)

    def nouveau(e):
        assert e["operation"] not in ops
        ops[e["operation"]] = True

    synchroniser(b.j, "p", ops.get, nouveau)
    assert len(ops) == 2
    assert dernier(b.j, "p")["accuse"] and len(b.appels) == 1


def test_crash(dossier):
    b = Banc(dossier().store)

    def crash(*a):
        raise SystemExit

    b.lancer = crash
    with pytest.raises(SystemExit):
        b.appel()
    retirer(b.j, "v1")
    activer(b.j, {"version": "v2"})
    with pytest.raises(Conflit):
        resoudre(b.j, "p", 1, "op", "v2")
    assert b.solde() == 4 and b.appel().suite == "rapprocher" and not b.appels


def test_reprise_avant_engagement(dossier):
    b = Banc(dossier().store)

    def crash(a):
        raise SystemExit()

    b.absent = crash
    with pytest.raises(SystemExit):
        b.appel()
    assert b.solde() == 4 and not b.appels
    b.absent = lambda a: True
    assert b.appel().issue == "accepte"
    assert b.solde() == 4 and len(b.appels) == 1


def test_json_illisible_apres_confirmation(dossier):
    from enrich.prospection.sender import SenderResult
    from enrich.prospection.sortie import controler

    b = Banc(dossier().store)
    b.appel()
    assert (
        controler(b.j, b.ref, "sender", "t1", SenderResult, "{", 0)["etat"]
        == "consigner"
    )
    assert len(b.appels) == 1 and b.appel().reference_fournisseur == "r1"


@pytest.mark.parametrize(
    "interruption", ["avant_engagement", "apres_appel", "avant_report"]
)
def test_consultation_apres_reprise(dossier, interruption):
    from time import perf_counter

    from enrich.prospection.journal import Journal
    from enrich.prospection.reports import suivi

    b = Banc(dossier().store)

    def couper(*args):
        if interruption == "apres_appel":
            b.envoyer(*args)
        raise SystemExit()

    if interruption == "avant_engagement":
        b.absent = couper
    if interruption == "apres_appel":
        b.lancer = couper
    if interruption == "avant_report":
        assert b.appel().issue == "accepte"
        with pytest.raises(SystemExit):
            synchroniser(b.j, "p", lambda op: False, couper)
    else:
        with pytest.raises(SystemExit):
            b.appel()
    b.j = Journal(b.j.store)
    b.chercher = lambda k: Confirmation(k, "accepte", "r1", "Accepté")
    b.absent = lambda a: True
    if interruption == "avant_engagement":
        b.appel()
    if interruption == "apres_appel":
        b.appel(op="rapprocher")
    reports = {}
    debut = perf_counter()
    assert synchroniser(
        b.j, "p", reports.get, lambda e: reports.update({e["operation"]: True})
    )
    with b.j.store.transaction() as db:
        p = db.execute("SELECT * FROM pr_parcours WHERE id='p'").fetchone()
        s = suivi(db, p)
        assert (
            s["statut"] == "Envoyé"
            and s["tentatives"][0]["reference_fournisseur"] == "r1"
        )
        assert s["evenements"][-1]["motif"] == "Accepté" and len(b.appels) == 1
    duree = perf_counter() - debut
    import json
    import os
    from pathlib import Path

    if sortie := os.getenv("ENRICH_RECETTE_SC005"):
        (Path(sortie) / f"{interruption}.json").write_text(
            json.dumps({"suivi": s, "secondes": duree}, ensure_ascii=False)
        )
    print("SC005", interruption, duree)
    assert duree < 120


def test_opposition_survit_au_report_et_a_la_reselection(dossier):
    from enrich.prospection.journal import Journal, desinscrire

    b = Banc(dossier().store)
    desinscrire(b.j, personne="d2")

    def panne(e):
        raise TimeoutError()

    assert not synchroniser(b.j, "p", lambda op: False, panne)
    b.j = Journal(b.j.store)
    assert dernier(b.j, "p")["motif"] == "Désinscription"
    ops = {}
    assert synchroniser(b.j, "p", ops.get, lambda e: ops.update({e["operation"]: True}))
    b.j.liberer(b.ref)
    with pytest.raises(Conflit):
        b.j.reserver("p2", "w", "d2", "s2", "e", 2)
    assert not b.appels and b.solde() == 5


def test_retrait_report_indisponible(dossier):
    from enrich.prospection.journal import Journal, retrait

    b = Banc(dossier().store)

    def panne(e):
        raise TimeoutError()

    def lire(a):
        retrait(Journal(b.j.store), b.ref, "op")
        assert not synchroniser(b.j, "p", lambda op: False, panne)
        return True

    b.absent = lire
    assert b.appel().issue == "bloque"
    assert b.solde() == 5 and not b.appels
    with pytest.raises(PermissionError):
        b.appel("suivant")
