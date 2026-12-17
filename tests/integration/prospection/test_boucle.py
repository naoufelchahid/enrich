"""Deux transports Zeroshot simulés, avec perte de réponse après exécution."""

from datetime import timedelta
from unittest.mock import Mock

from enrich.prospection.capacites import Session
from enrich.prospection.depart import Conditions, Depart, solde
from enrich.prospection.fournisseur import Confirmation, Fournisseur
from enrich.prospection.journal import Journal
from enrich.prospection.pilotage import retour, transmettre
from enrich.prospection.reports import dernier
from enrich.prospection.ressources import activer
from enrich.prospection.sender import SenderInput, consolider, fiche
from enrich.worker import reprendre_graphes
from tests.integration.prospection.test_journee import now, preparer, suivant
from tests.integration.prospection.test_revue import contexte, ouvrir, revue


class Moteur:
    def __init__(self, executer):
        self.executer = executer
        self.runs = {}
        self.observes = set()

    def submit(self, cle, entree):
        assert cle == entree["cle"] and cle not in self.runs
        self.runs[cle] = self.executer(entree)
        raise TimeoutError()

    def lookup(self, cle):
        assert cle in self.runs
        return "run-" + cle

    def observe(self, run):
        if run not in self.observes:
            self.observes.add(run)
            raise TimeoutError()
        return self.runs[run.removeprefix("run-")]


def test_boucle(dossier):
    from enrich.prospection.api import Selection
    from enrich.prospection.selection import modifier

    j = preparer(dossier, 80, 100)
    with j.store.transaction() as db:
        modifier(
            db,
            "w",
            "u",
            Selection(
                operation="autre-campagne",
                action="selectionner",
                personnes=[{"id": f"{i:03}", "version": 0} for i in range(80, 100)],
            ),
        )
        db.execute("UPDATE pr_selections SET date=NULL WHERE personne IN ('098','099')")
    activer(j, {"version": "v1"})
    appels = []
    reports = {}
    conditions = Conditions(
        now, now + timedelta(hours=1), 100, "e", "Samir Idrissi", True, True, ()
    )

    def lancer(k, m):
        appels.append(m["cible"])
        assert m["cible"] == f"p{len(appels) - 1}@example.org"
        return Confirmation(k, "accepte", f"r{len(appels)}", "Accepté")

    transport = Fournisseur(
        lancer,
        Mock(),
        {"direct", "sans_signature", "sans_retry", "correlation", "arbitrage"},
    )

    def pilote(req):
        if req["phase"] == "debut":
            ref = suivant(j)
            assert ref
            if not dernier(j, ref.id):
                transmettre(j, ref, lambda p: True)
        else:
            ref = j.active()
            assert req["parcours_id"] == ref.id
            for n in ("synchroniser", "confirmer", "liberer"):
                retour(
                    j,
                    ref,
                    n,
                    reports.get,
                    lambda e: reports.update({e["operation"]: True}),
                )
        return dict(req, duree=1, references=[])

    def individuel(req):
        ref = j.active()
        assert req["parcours_id"] == ref.id
        ouvrir(j, ref, contexte(), "Samir Idrissi", "reviewer-v1")
        token = revue(j, ref, 1, True)["validation_id"]
        service = Depart(
            Session(j, ref, "sender", {"depart_controle"}),
            lambda m: conditions,
            lambda a: True,
            transport,
            lambda: now,
        )
        t = "t" + req["personne_id"]
        r = service.depart_controle("soumettre", ref.id, ref.revision, token, t)
        assert r.issue == "accepte"
        with j.store.transaction() as db:
            f = fiche(db, t)
            consolider(
                r,
                f,
                SenderInput(
                    date_reference="2026-12-16",
                    mode="commercial",
                    validation_id=token,
                    empreinte=f.identification.empreinte_message,
                    tentative_id=t,
                    etat_durable={},
                ),
            )
        return dict(
            req,
            duree=1,
            references=[r.reference_fournisseur],
            etat=r.issue,
            motif=r.motif,
        )

    ports = {"pilotage": Moteur(pilote), "individuel": Moteur(individuel)}
    for _ in range(841):
        reprendre_graphes(Journal(j.store), ports, now.timestamp(), espace="w")
    assert len(reports) == 100 and not j.active()
    assert len(appels) == len(set(appels)) == 80
    assert solde(j, "2026-12-16", 100) == 20
    assert [len(p.runs) for p in ports.values()] == [200, 80]
    with j.store.transaction() as db:
        assert (
            db.execute(
                "SELECT count(*) FROM pr_etapes WHERE resultat IS NULL"
            ).fetchone()[0]
            == 0
        )
        assert (
            db.execute(
                "SELECT count(*) FROM pr_parcours WHERE etape='bloque'"
            ).fetchone()[0]
            == 20
        )


def test_retrait_avant_lancement(dossier):
    from enrich.prospection.journal import retrait

    j = preparer(dossier)
    ref = suivant(j)
    req = transmettre(j, ref, lambda p: True)
    assert transmettre(j, ref, lambda p: True) == req
    retrait(j, ref, "retrait")
    ports = {"individuel": Mock(), "pilotage": Mock()}
    ports["pilotage"].submit.side_effect = TimeoutError
    for _ in range(2):
        reprendre_graphes(Journal(j.store), ports, now.timestamp(), espace="w")
    ports["individuel"].submit.assert_not_called()
    assert ports["pilotage"].submit.call_args.args[1]["phase"] == "retour"


def test_retour_perime(dossier):
    import pytest

    from enrich.prospection.journal import Conflit

    j = preparer(dossier)
    port = Mock()
    port.submit.return_value = "run"
    port.observe.return_value = {"cle": "inconnue", "duree": 1, "references": []}
    with pytest.raises(Conflit):
        reprendre_graphes(j, {"pilotage": port}, now.timestamp(), espace="w")
    port.observe.return_value = None
    reprendre_graphes(j, {"pilotage": port}, now.timestamp(), espace="w")
    port.submit.assert_called_once()


def test_reveil_sender(dossier):
    import json

    from enrich.prospection.lancements import prochaine
    from enrich.prospection.reports import synchroniser
    from tests.integration.prospection.test_depart import Banc

    b = Banc(dossier().store)
    b.absent = Mock(side_effect=TimeoutError)
    assert b.appel().issue == "attente"
    assert synchroniser(b.j, "p", lambda op: True, lambda e: None)
    with b.j.store.transaction() as db:
        assert prochaine(db, "w", b.now) is None
        req = json.loads(prochaine(db, "w", b.now + timedelta(minutes=5))["entree"])
        assert req["operation"] == "soumettre" and req["tentative_id"] != "t1"

    b = Banc(dossier().store)
    b.lancer = Mock(side_effect=TimeoutError)
    assert b.appel().issue == "incertain"
    assert synchroniser(b.j, "p", lambda op: True, lambda e: None)
    with b.j.store.transaction() as db:
        req = json.loads(prochaine(db, "w", b.now)["entree"])
        assert req["operation"] == "rapprocher" and req["tentative_id"] == "t1"


def test_tick_apres_perte_et_retrait(dossier, tmp_path):
    from types import SimpleNamespace

    from enrich.prospection.journal import retrait
    from enrich.storage import Store
    from enrich.worker import Worker

    j = preparer(dossier)
    cfg = SimpleNamespace(
        archive_dir=tmp_path / "archives", workspace_id="w", start_timeout=30
    )
    ref = suivant(j)
    req = transmettre(j, ref, lambda p: True)
    port = Mock()
    port.submit.side_effect = TimeoutError
    port.lookup.side_effect = [None, "individuel"]
    port.observe.return_value = None

    def tick():
        Worker(
            cfg,
            Store(j.store.path),
            Mock(),
            graphes={"individuel": port, "pilotage": Mock()},
        ).tick(now.timestamp())

    tick()
    retrait(j, ref, "annuler")
    tick()
    tick()
    port.submit.assert_called_once_with(req["cle"], req)
    assert port.lookup.call_count == 2
    port.observe.assert_called_once_with("individuel")


def test_reference_fournisseur_obligatoire(dossier):
    import pytest

    from enrich.prospection.journal import Conflit
    from enrich.prospection.lancements import achever
    from tests.integration.prospection.test_depart import Banc

    b = Banc(dossier().store)
    r = b.appel()
    with b.j.store.transaction() as db:
        row = {
            "parcours": "p",
            "execution": b.ref.execution,
            "cle": "cle",
            "revision": 1,
            "noeud": "individuel",
            "entree": '{"cle":"cle"}',
        }
        with pytest.raises(Conflit, match="Référence fournisseur perdue"):
            achever(
                db,
                row,
                "run",
                {"etat": r.issue, "motif": r.motif, "references": [], "duree": 1},
            )
