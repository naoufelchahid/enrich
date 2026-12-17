import pytest

from enrich.prospection.capacites import Session
from enrich.prospection.journal import Journal


def test_refus(dossier):
    d = dossier()
    j = Journal(d.store)
    r = j.reserver("a", "w", "p", "s", "e", 1)
    for outils in [None, {"shell", "search"}, {"search", "mcp_herite"}]:
        with pytest.raises(PermissionError):
            Session(j, r, "recherche", outils)
    s = Session(j, r, "recherche", {"search"})
    assert s.autoriser("search", r, "recherche") == r
    for outil, role in [
        ("fetch_content", "recherche"),
        ("search", "writer"),
        ("shell", "recherche"),
    ]:
        with pytest.raises(PermissionError):
            s.autoriser(outil, r, role)
    with pytest.raises(PermissionError):
        Session(j, r, "recherche", {"search"}, correction=True)
    with j.store.transaction() as db:
        db.execute("update pr_parcours set revision=2")
    with pytest.raises(PermissionError):
        s.autoriser("search", r, "recherche")


@pytest.mark.parametrize(
    "role", ["recherche", "persona", "angle", "writer", "reviewer", "sender"]
)
def test_session_heritee_interdite(dossier, role):
    j = Journal(dossier().store)
    r = j.reserver("a", "w", "p", "s", "e", 1)
    with pytest.raises(PermissionError):
        Session(j, r, role, {"message_user"})
    s = Session(j, r, role, set())
    with pytest.raises(PermissionError):
        s.autoriser("shell", r, role)
