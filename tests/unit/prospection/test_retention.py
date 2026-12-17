from datetime import UTC, datetime, timedelta

import pytest

from enrich.prospection.journal import Journal
from enrich.prospection.preuves import conserver
from enrich.prospection.reports import acquitter, inscrire
from enrich.prospection.retention import purger

FIN = datetime(2024, 2, 29, 14, tzinfo=UTC)
LIMITE = datetime(2025, 2, 28, 14, tzinfo=UTC)


def fermer(dossier, monkeypatch):
    j = Journal(dossier().store)
    ref = j.reserver("p", "w", "a", "s", "e", 1)
    conserver(j, ref, "persona", {"texte": "privé"})
    with j.store.transaction() as db:
        inscrire(db, ref, "o", "accepte", "ok", 1)
        db.execute("INSERT INTO pr_oppositions VALUES('personne','b','date')")
        db.execute("INSERT INTO pr_messages(parcours,writer) VALUES('p','privé')")
        db.execute("INSERT INTO pr_format VALUES('[\"p\",1]',1,'privé')")
        db.execute("UPDATE pr_parcours SET transmission='accepte'")
    acquitter(j, "o", 1)
    monkeypatch.setattr(
        "enrich.prospection.journal.maintenant", lambda: FIN.isoformat()
    )
    j.liberer(ref)
    with j.store.transaction() as db:
        db.execute("""INSERT INTO pr_tentatives(id,parcours,cible,engagement,controles,resultat)
        VALUES('t','p','a@example.org',1,'privé','{"issue":"accepte"}')""")
    return j


def test_frontiere_et_minimum(dossier, monkeypatch):
    j = fermer(dossier, monkeypatch)
    assert purger(j.store, LIMITE - timedelta(microseconds=1)) == 0
    assert purger(j.store, LIMITE) == 1
    assert purger(Journal(j.store).store, LIMITE) == 0
    with j.store.transaction() as db:
        for table in ("pr_messages", "pr_format", "pr_pieces"):
            assert not db.execute(f"SELECT 1 FROM {table}").fetchone()
        assert tuple(
            db.execute(
                "SELECT cible,engagement,controles FROM pr_tentatives"
            ).fetchone()
        ) == ("a@example.org", 1, None)
        assert db.execute("SELECT cle FROM pr_oppositions").fetchone()[0] == "b"


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE pr_parcours SET actif=1",
        "UPDATE pr_parcours SET transmission='incertain'",
        "UPDATE pr_parcours SET transmission='engagee'",
        "UPDATE pr_tentatives SET resultat=NULL",
        "UPDATE pr_parcours SET report='en_attente'",
    ],
)
def test_preuves_intactes(dossier, monkeypatch, sql):
    j = fermer(dossier, monkeypatch)
    with j.store.transaction() as db:
        db.execute(sql)
    assert purger(j.store, LIMITE.replace(year=2040)) == 0
    with j.store.transaction() as db:
        assert db.execute("SELECT 1 FROM pr_pieces").fetchone()


@pytest.mark.parametrize("etat", ["reserve", "incertain"])
def test_recherche_sans_issue(dossier, monkeypatch, etat):
    from enrich.prospection.tinyfish import Regulateur

    j = fermer(dossier, monkeypatch)
    Regulateur(j.store, "test")
    with j.store.transaction() as db:
        db.execute("INSERT INTO pr_appels(id,dossier,etat) VALUES('a','p',?)", (etat,))
    assert purger(j.store, LIMITE) == 0
    with j.store.transaction() as db:
        db.execute("UPDATE pr_appels SET etat='ok'")
    assert purger(j.store, LIMITE) == 1


def test_invitation_sans_issue(dossier, monkeypatch):
    j = fermer(dossier, monkeypatch)
    with j.store.transaction() as db:
        db.execute(
            "CREATE TABLE pr_invitations(profil_id PRIMARY KEY,signal,engagement,resultat)"
        )
        db.execute(
            """INSERT INTO pr_invitations VALUES('x','{"parcours_id":"p"}',1,'{"linkedin_invitation_status":"Incertaine"}')"""
        )
    assert purger(j.store, LIMITE) == 0
    with j.store.transaction() as db:
        db.execute(
            """UPDATE pr_invitations SET resultat='{"linkedin_invitation_status":"Envoyée"}'"""
        )
    assert purger(j.store, LIMITE) == 1
    with j.store.transaction() as db:
        assert tuple(
            db.execute("SELECT profil_id,signal FROM pr_invitations").fetchone()
        ) == ("x", None)


@pytest.mark.parametrize(
    "nature,jours", [("officiel", 30), ("recrutement", 90), ("presse", 365)]
)
def test_validite_sans_rajeunissement(nature, jours):
    from enrich.prospection.recherche import reutilisable

    source = FIN.date()
    limite = source + timedelta(days=jours)
    consultation = source if nature == "officiel" else limite
    assert reutilisable("entreprise", nature, consultation, source, limite)
    assert not reutilisable(
        "entreprise", nature, consultation, source, limite + timedelta(days=1)
    )
    assert not reutilisable("personne", nature, consultation, source, limite)


def test_entretien_meme_si_transports_desactives(dossier, monkeypatch, tmp_path):
    from types import SimpleNamespace
    from unittest.mock import Mock

    from enrich.worker import Worker

    j = fermer(dossier, monkeypatch)
    cfg = SimpleNamespace(
        archive_dir=tmp_path / "archives", workspace_id="w", start_timeout=30
    )
    Worker(cfg, j.store, Mock()).tick(LIMITE.timestamp())
    with j.store.transaction() as db:
        assert not db.execute("SELECT 1 FROM pr_messages").fetchone()
