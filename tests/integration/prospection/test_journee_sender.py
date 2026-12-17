"""Recette du service seul avec 100 réservations de campagne injectées."""

from datetime import UTC, datetime, timedelta
from time import perf_counter

from enrich.prospection.capacites import Session
from enrich.prospection.cibles import arbitrer
from enrich.prospection.consolidation import Plan
from enrich.prospection.depart import Conditions, Depart, solde
from enrich.prospection.fournisseur import Confirmation, Fournisseur
from enrich.prospection.journal import Journal
from enrich.prospection.reports import inscrire, suivi, synchroniser
from enrich.prospection.ressources import activer
from enrich.prospection.verification import Controle
from tests.integration.prospection.test_revue import contexte, ouvrir, revue


def test_cent(dossier):
    j = Journal(dossier().store)
    activer(j, {"version": "v1"})
    now = datetime(2026, 12, 16, 10, tzinfo=UTC)
    plan = Conditions(
        now,
        now + timedelta(hours=1),
        80,
        "e1",
        "Samir Idrissi",
        True,
        True,
        ("exclu.example",),
    )
    appels = []
    reports = {}
    durees = []

    def lancer(k, m):
        appels.append(m["cible"])
        assert m["cible"] not in appels[:-1] and not m["cible"].endswith(
            "@exclu.example"
        )
        return Confirmation(
            k, "accepte", "ref-" + str(len(appels)), "Acceptation simulée"
        )

    transport = Fournisseur(
        lancer,
        lambda k: None,
        {"direct", "sans_signature", "sans_retry", "correlation", "arbitrage"},
    )
    for i in range(100):
        ref = j.reserver(str(i), "w", "d2", f"campagne-{i // 20}", "e", i + 1)
        adresse = f"p{i % 80}@example.org" if i != 79 else "exclu@exclu.example"
        c = arbitrer(
            j,
            ref,
            Plan(ref, [], [], False),
            adresse,
            lambda a, r: Controle(a, r, 1, ["ok"]),
            lambda a: True,
            1,
        )
        if i >= 80:
            assert c.cle is None
            with j.store.transaction() as db:
                inscrire(db, ref, "dup" + str(i), "bloque", "Doublon", i + 1)
        else:
            ouvrir(j, ref, contexte(), "Samir Idrissi", "reviewer-v1")
            token = revue(j, ref, 1, True)["validation_id"]
            service = Depart(
                Session(j, ref, "sender", {"depart_controle"}),
                lambda m: plan,
                lambda a: True,
                transport,
                lambda: now,
            )
            r = service.depart_controle("soumettre", ref.id, 1, token, "t" + str(i))
            assert r.issue == ("bloque" if i == 79 else "accepte")
        debut = perf_counter()
        assert synchroniser(
            j, ref.id, reports.get, lambda e: reports.update({e["operation"]: True})
        )
        with j.store.transaction() as db:
            p = db.execute("SELECT * FROM pr_parcours WHERE id=?", (ref.id,)).fetchone()
            assert suivi(db, p)["evenements"][-1]["motif"]
        durees.append(perf_counter() - debut)
        j.liberer(ref)
    assert max(durees) < 120 and len(appels) == 79 and solde(j, "2026-12-16", 80) == 1
    print("100 fiches, durée maximale report et consultation", max(durees))
