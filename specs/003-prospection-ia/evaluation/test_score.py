import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/enrich-angle/scripts"))
from score import choisir


def cas(angle="ventes", appui=1, lien=2, hypotheses=None):
    return dict(angle=angle, tache="Préparer le devis", appui=appui, lien=lien,
                hypotheses=hypotheses or [])


def test_preuve_et_lien_avant_hypotheses():
    assert choisir([cas(), cas("charges", 2, 2, ["prix"])])["angle"] == "charges"


def test_hypotheses_avant_departage():
    assert choisir([cas("capacite", hypotheses=["stock"]), cas()])["angle"] == "ventes"



def test_sans_tache_defendable():
    assert choisir([cas(appui=0), cas(lien=0)]) is None
    assert choisir([]) is None


@pytest.mark.parametrize("champ,valeur", [
    ("angle", "autre"), ("appui", True), ("lien", 3), ("tache", " "),
    ("hypotheses", "prix"), ("hypotheses", ["Prix", " prix "]),
])
def test_invalide(champ, valeur):
    with pytest.raises(ValueError):
        choisir([{**cas(), champ: valeur}])


def test_poste_incompatible_exclut_meme_le_meilleur_score():
    incompatible = dict(cas("charges", 2, 2), pertinence_poste="incompatible")
    assert choisir([incompatible, cas()])["angle"] == "ventes"


def test_usage_couvert_ou_contrainte_incompatible():
    for etat in ("deja_couvert", "incompatible"):
        assert choisir([dict(cas(), besoin_ia=etat)]) is None


ANGLES = ("capacite", "ventes", "charges", "valeur")


@pytest.mark.parametrize("angle", ANGLES)
def test_chaque_angle_peut_gagner_sans_information_facultative(angle):
    autres = [dict(cas(a), pertinence_poste="pertinente", besoin_ia="documente")
              for a in ANGLES if a != angle]
    for champs in ({}, dict(pertinence_poste=None, besoin_ia=None),
                   dict(pertinence_poste="inconnue", besoin_ia="inconnu")):
        candidat = dict(cas(angle, 2, 2), **champs)
        assert choisir([*autres, candidat]) == {**candidat, "score": 4}


def test_egalite_stable_sans_priorite_ni_effet_du_nombre_de_taches():
    lot = [cas(a) for a in ANGLES]
    gagnants = set()
    for i in range(100):
        cle = f"parcours-{i}"
        angle = choisir(lot, parcours_id=cle)["angle"]
        autre = dict(cas("capacite"), tache="Autre tâche")
        assert choisir([autre, *reversed(lot)], parcours_id=cle)["angle"] == angle
        gagnants.add(angle)
    assert gagnants == set(ANGLES)


def test_egalite_exige_identifiant():
    with pytest.raises(ValueError, match="parcours_id"):
        choisir([cas(), cas("charges")])


def test_informations_manquantes_hors_departage():
    lot = [cas("capacite"), cas("valeur")]
    avant = choisir(lot, parcours_id="p42")["angle"]
    lot[0]["inconnues"] = ["poste", "usage IA", "budget"]
    lot[1]["inconnues"] = ["logiciel"]
    assert choisir(lot, parcours_id="p42")["angle"] == avant


@pytest.mark.parametrize("champ", ["pertinence_poste", "besoin_ia"])
def test_valeur_de_filtre_invalide(champ):
    with pytest.raises(ValueError):
        choisir([{**cas(), champ: "peut-etre"}])
