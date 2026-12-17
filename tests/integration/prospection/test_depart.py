from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Barrier

import pytest

from enrich.prospection.capacites import Session
from enrich.prospection.depart import Conditions, Depart, solde
from enrich.prospection.fournisseur import Confirmation, Fournisseur
from enrich.prospection.journal import Conflit, Journal, desinscrire, retrait
from enrich.prospection.ressources import activer, resoudre, retirer
from tests.integration.prospection.test_revue import debut, preparer, revue


class Banc:
    def __init__(self, store):
        self.j, self.ref = debut(store)
        self.token = revue(self.j, self.ref, 1, True)["validation_id"]
        with store.transaction() as db:
            db.execute("update pr_parcours set technique=0")
        self.now = datetime(2026, 12, 16, 10, tzinfo=UTC)
        self.plan = Conditions(
            self.now,
            self.now + timedelta(hours=2),
            5,
            "e1",
            "Samir Idrissi",
            True,
            True,
            (),
        )
        self.appels = []
        self.lire = lambda m: self.plan
        self.absent = lambda a: True
        self.lancer = self.envoyer
        self.chercher = lambda k: None

    def envoyer(self, k, m):
        self.appels.append((k, m))
        return Confirmation(k, "accepte", "r1", "Accepté")

    def service(self):
        return Depart(
            Session(Journal(self.j.store), self.ref, "sender", {"depart_controle"}),
            self.lire,
            self.absent,
            Fournisseur(
                self.lancer,
                self.chercher,
                {"direct", "sans_signature", "sans_retry", "correlation", "arbitrage"},
            ),
            lambda: self.now,
        )

    def appel(self, t="t1", op="soumettre"):
        return self.service().depart_controle(
            op, self.ref.id, self.ref.revision, self.token, t
        )

    def solde(self):
        return solde(Journal(self.j.store), "2026-12-16", 5)


def test_dix(dossier):
    for _ in range(10):
        b = Banc(dossier().store)
        assert b.appel().issue == "accepte"
        assert b.appel().reference_fournisseur == "r1"
        assert (
            len(b.appels) == 1 and b.appels[0][1]["corps"].count("Samir Idrissi") == 1
        )


@pytest.mark.parametrize("champ", ["objet", "signature", "cible", "corps"])
def test_mutation(dossier, champ):
    b = Banc(dossier().store)
    with b.j.store.transaction() as db:
        db.execute(
            "update pr_messages set message=json_set(message,?,'autre')",
            ("$." + champ,),
        )
    with pytest.raises(Conflit):
        b.appel()
    assert not b.appels


@pytest.mark.parametrize("action", ["retrait", "desinscription", "fin"])
@pytest.mark.parametrize("tard", [False, True])
def test_course(dossier, action, tard):
    b = Banc(dossier().store)
    bar = Barrier(2, timeout=5)

    def pause():
        bar.wait()
        bar.wait()

    def lancer(k, m):
        if tard:
            pause()
        return b.envoyer(k, m)

    b.lancer = lancer

    def absent(a):
        assert b.solde() == 4
        if not tard:
            pause()
        return True

    b.absent = absent
    if action == "fin" and tard:
        # L'horloge du transport est appelée juste après le commit.
        service = b.service()
        service.transport.lancer = lambda *args: pytest.fail("appel hors plage")
        service.transport.horloge = lambda: b.plan.fin
        assert (
            service.depart_controle("soumettre", "p", 1, b.token, "t1").motif
            == "Plage expirée sans appel"
        )
        assert b.solde() == 5
        retirer(b.j, "v1")
        activer(b.j, {"version": "v2"})
        for _ in range(2):
            assert resoudre(Journal(b.j.store), "p", 1, "op", "v2") == 2
        b.ref = b.j.active()
        preparer(b.j, b.ref)
        b.token = revue(b.j, b.ref, 1, True)["validation_id"]
        b.lancer = b.envoyer
        b.absent = lambda a: True
        b.now += timedelta(days=1)
        b.plan = replace(b.plan, debut=b.now, fin=b.now + timedelta(hours=1))
        assert b.appel("t2").issue == "accepte"
        return
    with ThreadPoolExecutor() as pool:
        f = pool.submit(b.appel)
        bar.wait()
        j = Journal(b.j.store)
        if action == "retrait":
            for _ in range(2):
                assert retrait(j, b.ref, "op") == (
                    "Tentative déjà engagée" if tard else "Sélection retirée"
                )
        elif action == "desinscription":
            desinscrire(j, personne="d2")
        else:
            b.now = b.plan.fin
        bar.wait()
        f.result()
    assert len(b.appels) == int(tard) and b.solde() == 5 - int(tard)


def test_concurrence(dossier):
    b = Banc(dossier().store)

    def run(i):
        try:
            b.appel(str(i))
        except Conflit:
            pass

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(run, range(8)))
    assert len(b.appels) == 1 and b.solde() == 4


@pytest.mark.parametrize("origine", ["destinataire", "expediteur", "indeterminee"])
def test_refus(dossier, origine):
    b = Banc(dossier().store)

    def perdu(k, m):
        b.envoyer(k, m)

    b.lancer = perdu
    assert b.appel().issue == "incertain"
    b.chercher = lambda k: Confirmation(k, "refuse", "r2", "Refus exact", origine)
    for _ in range(2):
        assert b.appel(op="rapprocher").origine_refus == origine
        assert b.solde() == 4 and len(b.appels) == 1


def test_consolidation(dossier):
    from enrich.prospection.sender import SenderInput, consolider, fiche

    b = Banc(dossier().store)
    r = b.appel()
    with b.j.store.transaction() as db:
        f = fiche(db, "t1")
    assert sum(len(v) for v in f.model_dump().values()) == 41
    ctx = SenderInput(
        date_reference="2026-12-16",
        mode="commercial",
        validation_id=b.token,
        empreinte=b.appels[0][1]["empreinte"],
        tentative_id="t1",
        etat_durable={},
    )
    assert consolider(r, f, ctx) == f
    with pytest.raises(Conflit):
        consolider(r.model_copy(update={"motif": "inventé"}), f, ctx)


def test_perte_cloture(dossier):
    import sqlite3

    b = Banc(dossier().store)
    with b.j.store.transaction() as db:
        db.execute(
            """CREATE TRIGGER perte BEFORE UPDATE OF cloture ON pr_tentatives WHEN NEW.cloture=1 BEGIN SELECT RAISE(ABORT,'perte'); END"""
        )
    service = b.service()
    service.transport.horloge = lambda: b.plan.fin
    with pytest.raises(sqlite3.IntegrityError):
        service.depart_controle("soumettre", "p", 1, b.token, "t1")
    assert not b.appels and b.solde() == 4 and b.appel().suite == "rapprocher"


def test_retours_perimes(dossier):
    b = Banc(dossier().store)
    for args in [("autre", 1, b.token), ("p", 2, b.token), ("p", 1, "faux")]:
        with pytest.raises(Conflit):
            b.service().depart_controle("soumettre", *args, "t")
    assert not b.appels and b.solde() == 5


def test_retrait_apres_crash(dossier):
    b = Banc(dossier().store)

    def crash(k, m):
        raise SystemExit()

    b.lancer = crash
    with pytest.raises(SystemExit):
        b.appel()
    for _ in range(2):
        assert retrait(Journal(b.j.store), b.ref, "retrait") == "Tentative déjà engagée"
    assert b.appel(op="rapprocher").issue == "incertain"
    assert not b.appels and b.solde() == 4


@pytest.mark.parametrize("action", ["retrait", "opposition"])
def test_fin_tardive(dossier, action):
    b = Banc(dossier().store)
    service = b.service()

    def fin():
        if action == "retrait":
            retrait(b.j, b.ref, "tardif")
        else:
            desinscrire(b.j, cible="a@example.org")
        return b.plan.fin

    service.transport.horloge = fin
    assert service.depart_controle("soumettre", "p", 1, b.token, "t1").issue == "bloque"
    assert b.solde() == 5 and not b.appels
    with pytest.raises((PermissionError, Conflit)):
        b.appel("t2")


@pytest.mark.parametrize(
    "motif", ["selection", "autorise", "signature", "plafond", "interdits"]
)
def test_controles_finaux(dossier, motif):
    b = Banc(dossier().store)
    b.plan = replace(
        b.plan,
        **{
            motif: {
                "signature": "autre",
                "plafond": 0,
                "interdits": ("example.org",),
            }.get(motif, False)
        },
    )
    assert b.appel().issue == ("attente" if motif == "plafond" else "bloque")
    assert b.solde() == 5 and not b.appels


@pytest.mark.parametrize("action", ["desinscription", "retrait"])
def test_apres_derniere_lecture(dossier, action):
    b = Banc(dossier().store)
    bar = Barrier(2, timeout=5)

    def lire(m):
        if b.solde() == 4:
            bar.wait()
            bar.wait()
        return b.plan

    b.lire = lire
    with ThreadPoolExecutor() as pool:
        f = pool.submit(b.appel)
        bar.wait()
        if action == "desinscription":
            desinscrire(Journal(b.j.store), personne="d2")
        else:
            retrait(Journal(b.j.store), b.ref, "retirer")
        bar.wait()
        assert f.result().issue == "bloque"
    assert not b.appels and b.solde() == 5


def test_suivi_apres_purge(dossier):
    from enrich.prospection.reports import suivi, synchroniser
    from enrich.prospection.retention import purger

    b = Banc(dossier().store)
    assert b.appel().issue == "accepte"
    assert synchroniser(b.j, b.ref.id, lambda op: True, lambda e: None)
    b.j.liberer(b.ref)
    assert purger(b.j.store, datetime(2040, 1, 1, tzinfo=UTC)) == 1
    with b.j.store.transaction() as db:
        p = db.execute("SELECT * FROM pr_parcours").fetchone()
        s = suivi(db, p)
        assert s["statut"] == "Envoyé"
        assert s["tentatives"][0]["controles"] == {}
        assert s["tentatives"][0]["verification"] is None
        assert s["tentatives"][0]["reference_fournisseur"] == "r1"
    assert b.solde() == 4
