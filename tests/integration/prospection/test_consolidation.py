from unittest.mock import Mock

import pytest

from enrich.prospection.cibles import arbitrer
from enrich.prospection.consolidation import Attestation, appliquer, consolider
from enrich.prospection.journal import Journal
from enrich.prospection.verification import Controle

VALEURS = {
    "site_web": "https://atlas.example",
    "ville": "Rabat",
    "activite_principale": "froid",
    "telephone": "123",
    "email_standard": "contact@atlas.example",
    "fonction_actuelle": "Direction",
    "profil_linkedin": "https://linkedin.example/in/a",
    "email_nominatif": "a@atlas.example",
}


def prepare(dossier, champ="email_nominatif", origine="officiel"):
    j = Journal(dossier().store)
    ref = j.reserver("p", "w", "a", "s", "e", 1)
    fiche = "personne" if champ in list(VALEURS)[5:] else "entreprise"
    p = {
        "fiche": fiche,
        "champ": champ,
        "avant": "old@atlas.example",
        "apres": VALEURS[champ],
        "preuve": "s",
        "motif": "publié",
    }
    preuve = Attestation(
        origine,
        "https://atlas.example"
        if origine == "officiel"
        else VALEURS["profil_linkedin"],
        "2026-12-16",
        "e",
        "a" if fiche == "personne" else None,
        champ,
        p["apres"],
        True,
        True,
    )
    plan = consolider(j, ref, ref, [p], {"s": preuve}, "2026-12-16")
    return j, ref, plan, p, preuve


def ok(cle, rev):
    return Controle(cle, rev, 100, ["ok"])


@pytest.mark.parametrize(
    "champ,origine",
    [(k, "officiel") for k in VALEURS] + [(k, "linkedin") for k in list(VALEURS)[5:]],
)
def test_onze(dossier, champ, origine):
    j, ref, plan, p, _ = prepare(dossier, champ, origine)
    crm = Mock()
    assert not crm.mock_calls
    cible = arbitrer(j, ref, plan, "old@atlas.example", ok, lambda _: True, 100)
    id = "a" if p["fiche"] == "personne" else "e"
    crm.lire.side_effect = [(id, p["avant"], 1), (id, p["apres"], 2)]
    crm.modifier.return_value = id
    assert appliquer(j, plan, cible, crm)[0]["accuse"]
    assert crm.modifier.call_count == 1


@pytest.mark.parametrize(
    "cas",
    [
        "invalid",
        "panne",
        "absent",
        "ancien",
        "contradiction",
        "cle",
        "revision",
        "bloque",
        "fin",
        "ailleurs",
    ],
)
def test_arret(dossier, cas):
    j, ref, plan, p, _ = prepare(dossier)
    crm = Mock()

    def verifier(cle, rev):
        assert rev == 2 and cle == p["apres"]
        if cas == "panne":
            raise TimeoutError
        if cas == "absent":
            return None
        return Controle(
            "autre" if cas == "cle" else cle,
            1 if cas == "revision" else rev,
            99 if cas == "ancien" else 100,
            ["ok", "invalid"]
            if cas == "contradiction"
            else ["invalid" if cas == "invalid" else "ok"],
        )

    cible = arbitrer(
        j,
        ref,
        plan,
        p["avant"],
        verifier,
        lambda _: cas != "bloque",
        100,
        depart=cas if cas in ("fin", "ailleurs") else None,
        standards=["contact@atlas.example"],
    )
    assert cible.etat == (
        "orientation_standard"
        if cas == "ailleurs"
        else "bloque"
        if cas in ("invalid", "bloque")
        else "examen"
    )
    appliquer(j, plan, cible, crm)
    assert not crm.mock_calls


def test_concurrent(dossier):
    j, ref, plan, p, preuve = prepare(dossier)
    autre = p | {"apres": "x@atlas.example", "preuve": "x"}
    from dataclasses import replace

    assert consolider(
        j,
        ref,
        ref,
        [p, autre],
        {"s": preuve, "x": replace(preuve, valeur=autre["apres"])},
        "2026-12-16",
    ).doute
    assert not consolider(
        j, ref, ref, [p], {"s": replace(preuve, origine="presse")}, "2026-12-16"
    ).admis
    cible = arbitrer(j, ref, plan, p["avant"], ok, lambda _: True, 100)
    crm = Mock()
    crm.lire.return_value = ("a", "autre", 2)
    assert not appliquer(j, plan, cible, crm)[0]["accuse"]
    crm.modifier.assert_not_called()


def test_rejeu_et_reponse_perdue(dossier):
    j, ref, plan, p, _ = prepare(dossier)
    cible = arbitrer(j, ref, plan, p["avant"], ok, lambda _: True, 100)
    crm = Mock()
    crm.lire.side_effect = [("a", p["avant"], 1), ("a", p["apres"], 2)]
    crm.modifier.side_effect = TimeoutError
    for _ in range(2):
        assert appliquer(j, plan, cible, crm)[0]["accuse"]
    crm.modifier.assert_called_once()


def test_deux_branches(dossier):
    j, ref, _plan, p, a = prepare(dossier)
    from enrich.prospection.journal import Conflit

    with pytest.raises(Conflit):
        consolider(j, ref, None, [p], {"s": a}, "2026-12-16")
    from dataclasses import replace

    for preuve in [
        replace(a, identite=False),
        replace(a, professionnelle=False),
        replace(a, rattachement=False),
        replace(a, personne="homonyme"),
        replace(a, valeur="autre"),
    ]:
        assert not consolider(j, ref, ref, [p], {"s": preuve}, "2026-12-16").admis
