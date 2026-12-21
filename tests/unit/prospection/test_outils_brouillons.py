import asyncio
import json

import pytest

from enrich.prospection.outils_brouillons import (
    creer,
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
    role = "identification"
    for _ in range(2):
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
        ("recherche", set()),
        ("identification", {"search_people", "get_person_profile"}),
        ("persona", set()),
        ("decision", set()),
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


def test_trace_native_limitee_au_parcours(dossier, monkeypatch):
    from datetime import UTC, datetime

    from enrich.prospection.traces_outils import lecture_native

    monkeypatch.setenv("CODEX_HOME", str(dossier))
    sessions = dossier / "sessions" / datetime.now(UTC).strftime("%Y/%m/%d")
    sessions.mkdir(parents=True)

    def ligne(kind, **payload):
        return json.dumps({"type": kind, "payload": payload}) + "\n"

    def appel(tool, status="completed", server="tinyfish", error=False):
        return ligne(
            "event_msg",
            type="item_completed",
            item={
                "type": "McpToolCall",
                "server": server,
                "tool": tool,
                "status": status,
                "arguments": {"query": "confidentiel"},
                "result": {"isError": error},
            },
        )

    f = sessions / "rollout-test.jsonl"
    f.write_text(
        ligne("session_meta", cwd=str(dossier))
        + ligne("response_item", role="user", content="ROLE_recherche parcours-test")
        + ligne("response_item", type="custom_tool_call", input="search()")
        + appel("get_wallet")
        + appel("search", "failed")
        + appel("search", error=True)
        + appel("search", server="autre")
        + appel("fetch_content")
    )
    assert not lecture_native(dossier, "parcours-test")["termine"]
    with f.open("a") as out:
        out.write(ligne("event_msg", type="task_complete"))
    trace = lecture_native(dossier, "parcours-test")
    assert trace["termine"] and trace["appels"] == ["get_wallet", "fetch_content"]
    assert "confidentiel" not in json.dumps(trace)
    assert not lecture_native(dossier, "autre")["appels"]


@pytest.mark.parametrize("succes", [1, 2, 3, None])
def test_reprises_linkedin_et_cache(dossier, monkeypatch, succes):
    from enrich.prospection import linkedin_brouillons as li
    from enrich.prospection.graphes_brouillons import executer_noeud

    appels, pauses = [], []

    async def attendre(secondes):
        pauses.append(secondes)

    async def lecture(outil, args):
        appels.append((outil, args))
        if len(appels) == succes:
            return {"sections": {"experience": "Direction commerciale"}}
        return {"sections": {"experience": "Il y a un problème\n\nRafraîchir la page\n\nRéessayer"}}

    monkeypatch.setattr(li, "lire_linkedin", lecture)
    monkeypatch.setattr(li.asyncio, "sleep", attendre)
    service = li.LinkedIn(dossier, {"linkedin": "https://linkedin.com/in/exemple"})
    resultat = asyncio.run(service.get_person_profile("exemple"))
    assert asyncio.run(service.get_person_profile("exemple")) == resultat
    assert len(appels) == (succes or 3)
    assert pauses == [30, 60][:len(appels) - 1]
    assert li.tentatives_epuisees(dossier) == (succes is None)
    if succes:
        assert resultat["etat"] == "ok"
        assert "Direction commerciale" in resultat["contenu"]
        return
    assert resultat["etat"] == "indisponible"
    (dossier / "plan.json").write_text(json.dumps({"parcours_id": "test"}))
    for etat in ("attente", "examen", "ok"):
        reponse = dict(
            role="identification", parcours_id="test", revision=1, etat=etat,
            motif=None if etat == "ok" else "Profil LinkedIn indisponible.",
            resultat={"fonction": None} if etat == "ok" else None,
        )
        executer_noeud(
            "sortie_identification", dossier,
            {"task": "p", "out_identification": json.dumps(reponse)},
        )
        validation = json.loads((dossier / "validation.json").read_text())
        assert "trois tentatives" in validation["refus"]
        assert not (dossier / "identification.json").exists()


@pytest.mark.parametrize("erreur", [TimeoutError, RuntimeError])
def test_distinction_delai_et_panne_linkedin(dossier, monkeypatch, erreur):
    from enrich.prospection import linkedin_brouillons as li

    pauses = []

    async def attendre(secondes):
        pauses.append(secondes)

    async def lecture(outil, args):
        raise erreur("Donnée privée")

    monkeypatch.setattr(li, "lire_linkedin", lecture)
    monkeypatch.setattr(li.asyncio, "sleep", attendre)
    service = li.LinkedIn(dossier, {"nom": "Contact", "societe": "Entreprise"})
    resultat = asyncio.run(service.search_people())
    assert "privée" not in str(resultat)
    if erreur is TimeoutError:
        assert pauses == [30, 60] and li.tentatives_epuisees(dossier)
    else:
        assert pauses == [] and not li.tentatives_epuisees(dossier)
        assert resultat["etat"] == "panne"


@pytest.mark.parametrize("texte", ["", "  ", None, "Something went wrong\nTry again"])
def test_experience_absente_ou_inexploitable(texte):
    from enrich.prospection.linkedin_brouillons import page_indisponible

    assert page_indisponible("get_person_profile", {"sections": {"experience": texte}})
