from fastapi.testclient import TestClient

from enrich.api import create_app
from enrich.config import Settings
from enrich.prospection.journal import Journal
from enrich.storage import Store


def test_droits(config_env):
    s = Settings.from_env(config_env)
    store = Store(s.database_path)
    j = Journal(store)
    j.reserver("a", s.workspace_id, "p", "s", "e", 1)
    c = TestClient(create_app(s, store, object()))
    h = {
        "Authorization": "Bearer " + s.service_secret,
        "X-Workspace": s.workspace_id,
        "X-Member": s.account_id,
        "X-Personnes": "p",
    }
    url = "/prospection/personnes/p/parcours"
    assert c.get(url).status_code == 401
    for k in ["X-Workspace", "X-Member", "X-Personnes"]:
        assert c.get(url, headers={**h, k: "autre"}).status_code == 403
    assert c.get(url, headers=h).status_code == 200
    url = "/prospection/selection"
    body = {
        "operation": "op",
        "personnes": [{"id": "p", "version": 0}],
        "action": "selectionner",
    }
    assert c.post(url, headers=h, json=dict(body, extra=True)).status_code == 422
    c.app.state.prospection.pop("selection")
    assert c.post(url, headers=h, json=body).status_code == 503
    c.app.state.prospection["selection"] = lambda db, body: {"ok": True}
    assert c.post(url, headers=h, json=body).json() == {"ok": True}
    c.app.state.prospection.clear()
    assert c.post(url, headers=h, json=body).json() == {"ok": True}
    assert c.post(url, headers=h, json=dict(body, action="retirer")).status_code == 409


def test_projection(dossier):
    from enrich.prospection.preuves import conserver, detail

    j = Journal(dossier().store)
    ref = j.reserver("p", "w", "a", "s", "e", 1)
    conserver(
        j, ref, "persona", {"resultat": {"limites_analyse": ["Profil inaccessible"]}}
    )
    with j.store.transaction() as db:
        assert detail(db, "p", 1)["pieces"]["limites"] == ["Profil inaccessible"]
        assert detail(db, "p", 2) == {}


def test_resolution_profil(config_env):
    from enrich.prospection.ressources import activer, retirer

    s = Settings.from_env(config_env)
    store = Store(s.database_path)
    j = Journal(store)
    activer(j, {"version": "v1"})
    j.reserver("a", s.workspace_id, "p", "s", "e", 1)
    activer(j, {"version": "v2"})
    c = TestClient(create_app(s, store, object()))
    h = {
        "Authorization": "Bearer " + s.service_secret,
        "X-Workspace": s.workspace_id,
        "X-Member": s.account_id,
        "X-Personnes": "p",
    }
    url = "/prospection/parcours/a/resolution"
    body = {
        "operation": "op",
        "preuve": "Version disponible",
        "revision": 1,
        "version": "v2",
    }
    assert c.post(url, headers=h, json=body).status_code == 409
    retirer(j, "v1")
    for _ in range(2):
        assert c.post(url, headers=h, json=body).json() == {
            "revision": 2,
            "suite": "controler_cible",
        }
    assert c.post(url, headers=h, json=dict(body, preuve="autre")).status_code == 409
