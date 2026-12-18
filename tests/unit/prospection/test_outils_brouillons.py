import asyncio
import json

import pytest

from enrich.prospection import web_brouillons as web
from enrich.prospection.outils_brouillons import (
    CollecteInterrompue,
    creer,
    verifier_collecte,
)


@pytest.fixture
def dossier(tmp_path):
    d = tmp_path / "essai"
    d.mkdir()
    (d / "prise.json").write_text(
        json.dumps(
            {
                "id": "p",
                "nom": "Nom Privé",
                "societe": "Entreprise",
                "site": "https://exemple.ma",
            }
        )
    )
    return d


def test_outils_web(dossier):
    srv = creer("recherche", dossier)
    assert {t.name for t in asyncio.run(srv.list_tools())} == {
        "search",
        "fetch_content",
        "get_research_budget",
    }
    for role in ("writer", "reviewer", "sender"):
        with pytest.raises(PermissionError):
            creer(role, dossier)


def test_web(dossier, monkeypatch):
    appels = []

    async def appel(produit, args):
        appels.append((produit, args))
        if produit == "get_search_usage":
            return {"owner": "me", "has_more": False, "items": []}
        return {"etat": "ok", "contenu": "https://exemple.ma/offres"}

    monkeypatch.setattr(web, "tinyfish", appel)
    w = web.Web(dossier, json.loads((dossier / "prise.json").read_text()))
    with pytest.raises(CollecteInterrompue):
        verifier_collecte(dossier, "recherche")
    with pytest.raises(ValueError):
        asyncio.run(w.fetch_content("https://autre.ma/"))
    for _ in range(2):
        assert asyncio.run(w.search("presse"))["etat"] == "ok"
    assert "https://exemple.ma/offres" in w.urls
    assert sum(k == "search" for k, _ in appels) == 1
    assert "Privé" not in str(appels)
    verifier_collecte(dossier, "recherche")
    assert (
        asyncio.run(w.fetch_content("https://exemple.ma/offres"))["etat"] == "attente"
    )
    with pytest.raises(CollecteInterrompue, match="quota"):
        verifier_collecte(dossier, "recherche")
    assert not any(k == "fetch_content" for k, _ in appels)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1",
        "https://u@exemple.ma",
        "https://www.linkedin.com/in/test",
        "https://localhost",
        "https://exemple.ma/?email=a",
        "https://exemple.ma/a%40b",
    ],
)
def test_url_hors_perimetre(url):
    with pytest.raises(ValueError):
        web.url_publique(url)


def test_compteur_ignore_les_lectures_anciennes(dossier, monkeypatch):
    async def releve(produit, args):
        return {
            "owner": "me",
            "has_more": False,
            "items": [
                {"created_at": "2026-12-14 09:57:21"},
                {"created_at": "2026-12-17 21:36:33"},
            ],
        }

    monkeypatch.setattr(web, "tinyfish", releve)
    reg = web.Regulateur(web.Store(dossier / "quota.sqlite"), "test")
    instant = web.datetime.fromisoformat("2026-12-17T21:39:42+00:00")
    assert asyncio.run(web.quota(reg, instant, "fetch_content"))
    with reg.store.transaction() as db:
        assert db.execute("SELECT solde FROM pr_quota").fetchone()[0] == 999


def test_linkedin_lecture_seule(dossier, monkeypatch):
    from enrich.prospection import linkedin_brouillons as li

    appels = []

    async def lecture(outil, args):
        appels.append((outil, args))
        return {
            "sections": {"experience": "Test"},
            "url": "https://www.linkedin.com/in/exemple/",
        }

    monkeypatch.setattr(li, "lire_linkedin", lecture)
    for role in ("identification", "persona"):
        assert {t.name for t in asyncio.run(creer(role, dossier).list_tools())} == {
            "get_person_profile",
            "search_people",
        }
        service = li.LinkedIn(dossier, json.loads((dossier / "prise.json").read_text()))
        asyncio.run(service.search_people())
        with pytest.raises(PermissionError):
            asyncio.run(service.get_person_profile("autre"))
        asyncio.run(service.get_person_profile("exemple"))
    assert appels == [
        ("search_people", {"keywords": "Nom Privé Entreprise"}),
        (
            "get_person_profile",
            {"linkedin_username": "exemple", "sections": "experience"},
        ),
    ]


def test_lien_twenty(dossier):
    from enrich.prospection.linkedin_brouillons import LinkedIn

    service = LinkedIn(
        dossier, {"linkedin": "https://www.linkedin.com/in/nom/?trk=test"}
    )
    assert asyncio.run(service.search_people())["linkedin_username"] == "nom"
    with pytest.raises(PermissionError):
        asyncio.run(service.get_person_profile("inconnu"))


@pytest.mark.parametrize(
    ("role", "noms"),
    [
        ("recherche", {"search", "fetch_content", "get_research_budget"}),
        ("identification", {"search_people", "get_person_profile"}),
        ("persona", {"search_people", "get_person_profile"}),
        ("angle", {"classer_angles"}),
        ("writer", set()),
        ("reviewer", set()),
        ("sender", set()),
    ],
)
def test_approbations_limitees_au_role(dossier, role, noms):
    import tomllib

    from enrich.prospection.outils_brouillons import serveur

    serveurs = tomllib.loads(serveur(role, dossier))["mcp_servers"]
    if not noms:
        assert serveurs == {}
        return
    assert set(serveurs) == {"enrich"}
    assert set(serveurs["enrich"]["enabled_tools"]) == noms
    assert serveurs["enrich"]["tools"] == {
        nom: {"approval_mode": "approve"} for nom in noms
    }


def test_declaration_agent_ne_prouve_pas_un_refus(dossier):
    from enrich.prospection.graphes_brouillons import noeud

    raw = {
        "task": "p",
        "out_recherche": json.dumps({"motif": "MCP_APPROBATION_REQUISE"}),
    }
    with pytest.raises(CollecteInterrompue, match="Aucun appel TinyFish"):
        noeud("sortie_recherche", dossier, raw)
    assert not list(dossier.glob("refus_mcp*"))


def test_trace_mcp_sans_contenu(dossier, monkeypatch):
    from enrich.prospection.traces_outils import noter, publier

    async def search(self, etape, langue="fr"):
        return {"etat": "ok", "contenu": "privé"}

    monkeypatch.setattr(web.Web, "search", search)
    serveur = creer("recherche", dossier)
    asyncio.run(serveur.call_tool("search", {"etape": "presse"}))
    noter(dossier, "recherche", "sortie")
    noter(dossier, "identification", "entree")
    publier(dossier, "essai", json.loads((dossier / "prise.json").read_text()))
    trace = (dossier.parent / "tool-correctness/attente/essai.json").read_text()
    assert "privé" not in trace.lower() and "presse" not in trace
    assert json.loads(trace) == {
        "recherche": {
            "termine": True,
            "appels": ["search"],
            "alternatives": ["search", "fetch_content"],
        },
        "identification": {
            "termine": False,
            "appels": [],
            "alternatives": ["search_people"],
        },
    }


def test_budget_mcp_et_curseurs(dossier, monkeypatch):
    appels = []

    async def historique(nom, args):
        appels.append((nom, args))
        assert set(args) <= {"start_after", "limit", "cursor"}
        return {
            "owner": "me",
            "items": [{"created_at": args["start_after"]}],
            "has_more": "cursor" not in args,
            "next_cursor": "suite",
        }

    monkeypatch.setattr(web, "tinyfish", historique)
    service = web.Web(dossier, {"id": "p"})
    budget = asyncio.run(service.get_research_budget())
    assert budget == {
        "search_remaining": 498,
        "fetch_remaining": 998,
        "search_allowed": True,
        "fetch_allowed": True,
        "dossier_budget_remaining": 20,
        "retry_after": None,
        "resume": None,
        "review_required": False,
    }
    assert [n for n, _ in appels] == ["get_search_usage"] * 2 + ["list_fetch_usage"] * 2
    assert [a.get("cursor") for _, a in appels] == [None, "suite"] * 2
    with pytest.raises(CollecteInterrompue, match="Aucun appel Search"):
        verifier_collecte(dossier, "recherche")
    with service.regulateur().store.transaction() as db:
        assert not db.execute("SELECT 1 FROM pr_appels").fetchall()

    async def invalide(nom, args):
        return {"items": [], "owner": "me", "has_more": True, "next_cursor": "même"}

    monkeypatch.setattr(web, "tinyfish", invalide)
    inconnu = asyncio.run(service.get_research_budget())
    assert inconnu["search_remaining"] is inconnu["fetch_remaining"] is None
    assert not inconnu["search_allowed"] and not inconnu["fetch_allowed"]
    with pytest.raises(CollecteInterrompue, match="quota"):
        verifier_collecte(dossier, "recherche")


def test_budget_reservation_et_delai(dossier):
    r = web.Web(dossier, {"id": "p"}).regulateur()
    r.quota("fetch_content", 8, 200)
    r.quota("search", 3, 200)
    produits = {"search", "fetch_content"}
    op = r.reserver("p", "page", "fetch_content", {"url": "https://exemple.ma"}, 100)
    b = r.bilan("p", 101, produits)
    assert b["review_required"] and b["dossier_budget_remaining"] == 19
    assert not b["search_allowed"] and b["fetch_remaining"] == 7
    r.terminer(op, 102, "limite", retry=12)
    b = r.bilan("p", 103, produits)
    assert b["retry_after"] == 11 and b["dossier_budget_remaining"] == 20
    assert b["resume"] == {"step": "page", "product": "fetch_content"}
    b = r.bilan("p", 115, produits)
    assert not b["search_allowed"] and b["fetch_allowed"]
    assert r.bilan("p", 201, produits)["fetch_remaining"] is None
