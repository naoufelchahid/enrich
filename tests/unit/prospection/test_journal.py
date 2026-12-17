from concurrent.futures import ThreadPoolExecutor

import pytest

from enrich.prospection import etapes, reports
from enrich.prospection.journal import Conflit, Journal
from enrich.storage import Store


def test_migration_verrou(tmp_path):
    s = Store(tmp_path / "db")
    with s.transaction() as db:
        db.execute("insert into campaigns(campaign_id) values('ancien')")
    j = Journal(s)
    Journal(s)

    def prendre(n):
        try:
            return j.reserver(str(n), "w", "p", "s", "e", n)
        except Conflit:
            return None

    with ThreadPoolExecutor(2) as pool:
        (ref,) = [r for r in pool.map(prendre, [1, 2]) if r]
    with s.transaction() as db:
        assert db.execute("select campaign_id from campaigns").fetchone()[0] == "ancien"
    key = etapes.preparer(j, ref, "recherche", "op", {"x": 1})
    assert etapes.preparer(j, ref, "recherche", "op", {"x": 1}) == key
    etapes.lier(j, ref, key, "run")
    with pytest.raises(Conflit):
        etapes.terminer(j, ref, key, "autre", {}, 1)
    etapes.terminer(j, ref, key, "run", {"a": 1}, 1, ["src"])
    assert etapes.lire(j, ref, key)["references"] == ["src"]
    with pytest.raises(Conflit):
        etapes.terminer(j, ref, key, "run", {}, 1)
    with pytest.raises(RuntimeError), s.transaction() as db:
        reports.inscrire(db, ref, "fin", "stop", "motif", 1)
        raise RuntimeError()
    assert reports.dernier(j, ref.id) is None
    with s.transaction() as db:
        reports.inscrire(db, ref, "fin", "stop", "motif", 1)
    assert reports.dernier(j, ref.id)["motif"] == "motif"
    with pytest.raises(Conflit):
        reports.acquitter(j, "fin", 2)
    reports.acquitter(j, "fin", 1)
    assert reports.dernier(j, ref.id)["accuse"]


def test_reprise_et_liberation(tmp_path):
    j = Journal(Store(tmp_path / "db"))
    r = j.reserver("a", "w", "p", "s", "e", 1)
    assert Journal(j.store).active() == r
    with pytest.raises(Conflit):
        j.liberer(r)
    with j.store.transaction() as db:
        reports.inscrire(db, r, "op", "examen", "incident", 3)
    reports.acquitter(j, "op", 3, incident="indisponible")
    with pytest.raises(Conflit):
        j.liberer(r)
    reports.acquitter(j, "op", 3)
    j.liberer(r)
    with pytest.raises(Conflit):
        j.reserver("b", "w", "p", "s", "e", 1)
    assert j.reserver("b", "w", "p", "s2", "e", 2).generation == 2
