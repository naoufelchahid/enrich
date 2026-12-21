import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from enrich.prospection.catalogue_fixe import ACTIF, catalogue_fixe, proposer
from enrich.prospection.comparateur_sectoriel import ORIGINE, application
from enrich.prospection.graphes_brouillons import (
    RACINE,
    configuration,
    executer_noeud,
    verifier_redaction,
)


@pytest.fixture
def catalogue():
    return catalogue_fixe(RACINE, "HEAD")


def test_toutes_les_combinaisons(catalogue):
    assert "P5" not in catalogue["modeles"]
    assert len(catalogue["mails"]) == 126
    assert len({v[0] for v in catalogue["mails"].values()}) == 42
    assert len({v[1] for v in catalogue["mails"].values()}) == 42
    for cle, blocs in catalogue["mails"].items():
        code, x, y = cle.split("-")
        ref = catalogue["modeles"][code]
        assert blocs == [ref["accroches"][x], ref["offres"][y], ref["invitation"]]
        assert 3 <= len(ref["objet"].split()) <= 8
        corps = "\n\n".join(["Bonjour,", *blocs])
        assert 40 <= len(corps.split()) <= 100 and corps.count("?") <= 2
        taille = {"P": "petite", "M": "moyenne", "G": "grande"}[code[0]]
        assert not verifier_redaction(ref["objet"], corps, taille)


def test_priorite_axe(catalogue):
    options = proposer(catalogue, "collectif", ["G2-A-B"])
    assert len(options) == 44
    assert all(k.startswith("G") for k in options)
    assert "G2-A-B" not in options
    catalogue["mails"] = {"P1-B-A": []}
    assert not proposer(catalogue, "collectif", [])


def test_activation_explicite(tmp_path, catalogue):
    db = sqlite3.connect(tmp_path / "queue.sqlite")
    with db:
        db.execute("CREATE TABLE campagnes_brouillons(etat TEXT)")
        db.execute("INSERT INTO campagnes_brouillons VALUES (?)", ('{"actif":true}',))
    client = TestClient(application(tmp_path), base_url=ORIGINE)
    url = "/activer"
    choix = {"revision": catalogue["revision"], "ids": ["P1-A-B"]}
    assert client.get("/catalogue").json()["actif"] is None
    assert client.post(url, json=choix).status_code == 403
    client.headers.update({"Origin": ORIGINE})
    assert client.post(url, json=choix).status_code == 409
    with db:
        db.execute("UPDATE campagnes_brouillons SET etat=?", ('{"actif":false}',))
    db.close()
    for invalide in [{"revision": "ancienne"}, {"ids": []}, {"ids": ["inconnu"]}]:
        assert client.post(url, json=choix | invalide).status_code == 422
    assert not (tmp_path / ACTIF).exists()
    assert client.post(url, json=choix).status_code == 200
    assert client.get("/catalogue").json()["actif"] == choix


def test_writer_assemble_et_le_decideur_rechoisit(tmp_path, catalogue):
    def ecrire(nom, valeur):
        (tmp_path / nom).write_text(json.dumps(valeur))

    def lire(nom):
        return json.loads((tmp_path / nom).read_text())

    def noeud(nom, **extra):
        return executer_noeud(nom, tmp_path, {"task": "c", **extra})

    def sortie(role, **resultat):
        return json.dumps(
            {
                "parcours_id": "test",
                "role": role,
                "revision": 1,
                "etat": "ok",
                "resultat": resultat,
                "motif": None,
            }
        )

    ids = ["P1-A-A", "P2-C-B"]
    ecrire(ACTIF, {"revision": catalogue["revision"], "ids": ids})
    ecrire("plan.json", {"parcours_id": "test", "profil": "petite"})
    ecrire(
        "prise.json",
        {
            "id": "c",
            "nom": "Lina Test",
            "nom_complet": True,
            "secteur": "Electrical/electronic Manufacturing",
            "effectif": 32,
        },
    )
    ecrire("identification.json", {"fonction": "Direction"})
    _, r = configuration("individuelle", tmp_path, "petite")
    assert r["nodes"]["writer"]["kind"] == "script"
    recherche = sortie("recherche", faits=["Information privée"], incertitudes=[])
    for i, cle in enumerate(ids):
        entree = noeud("entree_decision", recherche_valide=recherche)
        req = json.loads(entree["output"]["valeur"])["donnees"]
        assert req["combinaisons"] == ids[i:]
        choix = sortie("decision", combinaison=cle, justification="Test")
        noeud("sortie_decision", out_decision=choix)
        noeud("writer")
        texte = lire("writer.json")
        m = catalogue["modeles"][cle.split("-")[0]]
        assert texte["objet"] == m["objet"]
        assert texte["corps"].split("\n\n") == [
            "Bonjour Lina Test,",
            *catalogue["mails"][cle],
        ]
        revue = sortie("reviewer", accepte=bool(i), observations=[] if i else ["Refus"])
        noeud("sortie_reviewer", out_reviewer=revue)
        assert noeud("correction")["signals"]["decision"] == (
            "fin" if i else "continuer"
        )
    noeud("validation")
    assert lire("validation.json")["combinaison"] == ids[1]
    assert "Information privée" not in str(lire("validation.json"))


def test_choix_hors_selection(tmp_path):
    for nom, valeur in {
        ACTIF: {},
        "plan.json": {"parcours_id": "p"},
        "prise.json": {"id": "c"},
        "options.json": ["P1-A-A"],
    }.items():
        (tmp_path / nom).write_text(json.dumps(valeur))
    sortie = json.dumps(
        {
            "role": "decision",
            "revision": 1,
            "parcours_id": "p",
            "etat": "ok",
            "motif": None,
            "resultat": {"combinaison": "P1-A-B", "justification": "Test"},
        }
    )
    rep = executer_noeud(
        "sortie_decision", tmp_path, {"task": "c", "out_decision": sortie}
    )
    assert rep["signals"]["decision"] == "examen"
    assert not (tmp_path / "writer.json").exists()


def test_aucun_ancien_mode_avant_activation(tmp_path):
    from datetime import datetime
    from types import SimpleNamespace

    from enrich.prospection.brouillons import Options
    from enrich.prospection.graphes_brouillons import preparer
    from enrich.prospection.ressources_brouillons import RevueInterrompue

    with pytest.raises(RevueInterrompue, match="Activez"):
        preparer(
            SimpleNamespace(data_dir=tmp_path),
            {"id": "contact", "effectif": 20},
            Options(approche="segmentation"),
            datetime.fromisoformat("2026-12-21T10:00:00Z"),
        )
