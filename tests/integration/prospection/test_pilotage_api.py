from fastapi.testclient import TestClient

from enrich.api import create_app
from enrich.config import Settings
from enrich.storage import Store


def test_plan_selection_suivi(config_env):
    s = Settings.from_env(config_env)
    c = TestClient(
        create_app(s, Store(s.database_path), object()),
        base_url="http://testserver/prospection/",
    )
    h = {
        "Authorization": "Bearer " + s.service_secret,
        "X-Workspace": s.workspace_id,
        "X-Member": s.account_id,
        "X-Personnes": "a,b",
    }
    c.headers.update(h)
    assert not c.get("plan").json()["actif"]
    plan = {
        "operation": "p",
        "version": 0,
        "expediteur": "e",
        "fuseau": "Africa/Casablanca",
        "jours": [1],
        "plages": [{"debut": "08:00", "fin": "10:00"}],
        "plafond": 5,
    }
    for _ in range(2):
        assert c.put("plan", json=plan).json()["version"] == 1
    assert c.put("plan", json=dict(plan, operation="p2")).status_code == 409
    assert (
        c.put(
            "plan", json=dict(plan, operation="p2", version=1, fuseau="inconnu")
        ).status_code
        == 422
    )
    lot = {
        "operation": "lot",
        "action": "selectionner",
        "personnes": [{"id": "a", "version": 0}, {"id": "b", "version": 1}],
    }
    res = c.post("selection", json=lot).json()
    assert [x["ok"] for x in res["resultats"]] == [True, False]
    assert c.post("selection", json=lot).json() == res
    assert c.get("suivi?jour=2026-12-16").json()["prets"] == 1
    assert (
        c.get("suivi?jour=2026-12-16", headers={"X-Personnes": "b"}).json()["prets"]
        == 0
    )
    assert c.get("suivi?jour=2026-12-16&curseur=bad").status_code == 422
    assert c.get("personnes/a/parcours").json() == []
    lot.update(operation="ret", action="retirer", personnes=[{"id": "a", "version": 1}])
    assert (
        c.post("selection", json=lot).json()["resultats"][0]["statut"]
        == "Non sélectionné"
    )


def test_pagination_et_retrait(config_env):
    from enrich.prospection.journal import Journal, reserver_dans

    s = Settings.from_env(config_env)
    store = Store(s.database_path)
    c = TestClient(
        create_app(s, store, object()), base_url="http://testserver/prospection/"
    )
    ids = [str(n).zfill(3) for n in range(60)]
    c.headers.update(
        {
            "Authorization": "Bearer " + s.service_secret,
            "X-Workspace": s.workspace_id,
            "X-Member": s.account_id,
            "X-Personnes": ",".join(ids),
        }
    )
    lot = {
        "operation": "a",
        "personnes": [{"id": id, "version": 0} for id in ids],
        "action": "selectionner",
    }
    assert c.post("selection", json=lot).status_code == 200
    page = c.get("suivi").json()
    assert page["prets"] == 60 and len(page["personnes"]) == 50
    assert (
        len(c.get("suivi", params={"curseur": page["curseur"]}).json()["personnes"])
        == 10
    )
    with Journal(store).store.transaction() as db:
        reserver_dans(db, "p", s.workspace_id, "000", "a", "e", 1)
        db.execute(
            "UPDATE pr_selections SET statut='En traitement',parcours='p' WHERE personne='000'"
        )
        db.execute("UPDATE pr_parcours SET transmission='engagee'")
    lot.update(operation="b", action="retirer", personnes=[{"id": "000", "version": 1}])
    for _ in range(2):
        assert (
            c.post("selection", json=lot).json()["resultats"][0]["motif"]
            == "Tentative déjà engagée"
        )
    assert (
        c.get("personnes/000/parcours").json()[0]["motif"] == "Tentative déjà engagée"
    )
