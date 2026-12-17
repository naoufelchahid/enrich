import json

import pytest

from enrich.prospection.cibles import arbitrer
from enrich.prospection.consolidation import Plan
from enrich.prospection.journal import Conflit, Journal
from enrich.prospection.ressources import activer, resoudre, retirer
from enrich.prospection.revue import historique, ouvrir, traiter
from enrich.prospection.validation import verifier
from enrich.prospection.verification import Controle
from tests.unit.prospection.test_message import contexte
from tests.unit.prospection.test_modeles_recherche import exemple


def debut(store):
    j = Journal(store)
    activer(j, {"version": "v1"})
    ref = j.reserver("p", "w", "d2", "s", "e", 1)
    with j.store.transaction() as db:
        db.execute("update pr_parcours set technique=2")
    preparer(j, ref)
    return j, ref


def preparer(j, ref):
    cible = arbitrer(
        j,
        ref,
        Plan(ref, [], [], False),
        "a@example.org",
        lambda cle, rev: Controle(cle, rev, 1, ["ok"]),
        lambda cle: True,
        1,
    )
    assert cible.etat == "commercial" and cible.ref == ref
    ctx = contexte().model_copy(
        update={"version_profil_commercial": f"v{ref.revision}"}
    )
    ouvrir(j, ref, ctx, "Samir Idrissi", "reviewer-v1")


def sortie(ref, role, resultat, etat="ok"):
    return {
        "parcours_id": ref.id,
        "revision": ref.revision,
        "role": role,
        "etat": etat,
        "motif": None if etat == "ok" else "Incident",
        "resultat": resultat,
    }


def texte(j, ref, v, rang=0):
    w = exemple("writer")
    w["email"]["objet"] += str(v)
    w["tracabilite"].update(
        variante_utilisee=contexte().brief_commercial.variante_retenue,
        version_profil_commercial=f"v{ref.revision}",
    )
    if v > 1:
        w["corrections"] = {
            "version": v,
            "version_precedente": v - 1,
            "corrections_appliquees": [1],
            "modifications_effectuees": [{"rang": 1, "changement": "Objet précisé"}],
        }
    return traiter(j, ref, "writer", v, sortie(ref, "writer", w), rang)


def revue(j, ref, v, ok=False, rang=0):
    ctx = texte(j, ref, v, rang)["entree"]
    r = exemple("reviewer")
    r.update(
        version=v,
        empreinte=ctx["empreinte"],
        angle_controle="charges",
        niveau_personnalisation="A",
        version_profil_commercial=f"v{ref.revision}",
    )
    if ok:
        for k in (
            "lecture_destinataire",
            "lecture_commerciale",
            "controle_redactionnel",
        ):
            for e in r[k].values():
                e["evaluation"] = "conforme"
        r.update(verdict="accepted", motif="Conforme", corrections=[])
    else:
        r["corrections"] *= 2
    return traiter(j, ref, "reviewer", v, sortie(ref, "reviewer", r))


@pytest.mark.parametrize("version", [1, 2, 3])
def test_retrait(dossier, version):
    j, ref = debut(dossier().store)
    for v in range(1, version):
        assert revue(j, ref, v)["etat"] == "writer"
    token = revue(j, ref, version, True)["validation_id"]
    activer(j, {"version": "v2"})
    assert verifier(j, ref, token)["version"] == version
    retirer(j, "v1")
    with pytest.raises(Conflit):
        verifier(j, ref, token)
    for _ in range(2):
        j = Journal(j.store)
        assert resoudre(j, "p", 1, "op", "v2") == 2
    with pytest.raises(Conflit):
        texte(j, ref, 1)
    ref = j.active()
    preparer(j, ref)
    for v in (1, 2, 3):
        revue(j, ref, v, v == 3)
    assert len(historique(j, "p")) == version + 3
    with j.store.transaction() as db:
        assert tuple(
            db.execute("select technique,redaction from pr_parcours").fetchone()
        ) == (2, 2)


def test_refus_et_panne(dossier):
    j, ref = debut(dossier().store)
    for v in (1, 2):
        assert len(revue(j, ref, v)["entree"]["observations"]) == 1
    assert (
        traiter(j, ref, "writer", 3, sortie(ref, "writer", None, "panne"))["etat"]
        == "panne"
    )
    for rang in range(3):
        rep = traiter(Journal(j.store), ref, "writer", 3, "{", rang)
    assert rep["etat"] == "examen" and len(historique(j, "p")) == 2


def test_cloture(dossier):
    j, ref = debut(dossier().store)
    for v in (1, 2, 3):
        rep = revue(j, ref, v)
    assert rep["etat"] == "erreur_redaction"
    with pytest.raises(Conflit):
        texte(j, ref, 1)


def test_examen(dossier):
    j, ref = debut(dossier().store)
    assert (
        traiter(j, ref, "writer", 1, sortie(ref, "writer", None, "examen"))["etat"]
        == "examen"
    )
    assert not historique(j, "p")


@pytest.mark.parametrize(
    "champ", ["corps", "objet", "signature", "cible", "profil", "expediteur"]
)
def test_modification_apres_acceptation(dossier, champ):
    j, ref = debut(dossier().store)
    token = revue(j, ref, 1, True)["validation_id"]
    message = verifier(j, ref, token)
    message[champ] = "modifié"
    with j.store.transaction() as db:
        db.execute("UPDATE pr_messages SET message=?", (json.dumps(message),))
    with pytest.raises(Conflit):
        verifier(j, ref, token)


def test_controle_revoque(dossier):
    j, ref = debut(dossier().store)
    token = revue(j, ref, 1, True)["validation_id"]
    with j.store.transaction() as db:
        db.execute("DELETE FROM pr_cibles")
    with pytest.raises(Conflit):
        verifier(j, ref, token)


def test_v3_json_repare(dossier):
    j, ref = debut(dossier().store)
    for v in (1, 2):
        revue(j, ref, v)
    assert traiter(j, ref, "writer", 3, "{")["numero_correction_format"] == 1
    assert revue(Journal(j.store), ref, 3, True, rang=1)["etat"] == "valide"
    assert len(historique(j, "p")) == 3


def test_refus_formel(dossier):
    j, ref = debut(dossier().store)
    w = exemple("writer")
    w["tracabilite"]["variante_utilisee"] = contexte().brief_commercial.variante_retenue
    w["email"]["objet"] = " "
    rep = traiter(j, ref, "writer", 1, sortie(ref, "writer", w))
    assert rep["etat"] == "writer" and rep["entree"]["version"] == 2
    assert rep["entree"]["observations"][0]["passage"] == "objet"
    assert revue(j, ref, 2, True)["etat"] == "valide"
