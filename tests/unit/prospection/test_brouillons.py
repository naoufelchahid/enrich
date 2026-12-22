from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from enrich.prospection import depot
from enrich.prospection.brouillons import (
    BOITE,
    Commande,
    Etat,
    Options,
    piloter,
    prochaine,
)
from enrich.prospection.journal import Conflit, Journal
from enrich.storage import Store


@pytest.fixture
def banc(tmp_path, monkeypatch):
    store = Store(tmp_path / "test.sqlite")
    Journal(store)
    settings = SimpleNamespace(data_dir=tmp_path, workspace_id="w", account_id="m")
    ids = [str(i) for i in range(25)]
    rows = []
    with store.transaction() as db:
        db.execute(
            "INSERT INTO campaigns(rank,workspace,campaign_id) VALUES(1,'w','c')"
        )
        for p in ids:
            a = p + "@example.org"
            db.execute(
                "INSERT INTO writes(rank,operation,kind,crm_id,outcome,resolved) VALUES(1,?,'people',?,'created',1)",
                ("email:" + a, p),
            )
            rows.append(
                {
                    "id": p,
                    "nom": p,
                    "adresse": a,
                    "motif": "",
                    "campagne": "C",
                    "origine": "c",
                    "societe": "S",
                    "entreprise": "soc",
                    "effectif": 32,
                    "poste": "P",
                }
            )
    monkeypatch.setattr(depot, "catalogue", lambda _: rows)

    def rediger(s, l, o, t):
        assert l["id"] == o.choix[0]
        return {
            "objet": "Objet " + l["id"],
            "corps": "Corps",
            "runs": ["p", "i", "r"],
            "angle": "ventes",
        }

    monkeypatch.setattr(depot, "preparer", rediger)
    appels = []

    def appel(nom, **args):
        if nom == "searchMessages":
            return {
                "messages": [
                    {
                        "id": i,
                        "subject": f"Objet {i}",
                        "author": BOITE,
                        "folderPath": "drafts",
                        "recipients": "",
                    }
                    for i in range(len(appels))
                ]
            }
        assert nom == "saveDraft"
        assert args == {
            "from": BOITE,
            "subject": "Objet " + str(len(appels)),
            "body": (
                "Corps\n\n-- \nChahid Naoufel\n"
                "Consultant en transformation digitale, Data et IA\n"
                "Contexte Lab\n+212 7 64 47 69 26\ncontextelab.ma\n"
                "n.chahid@contextelab.ma\nlinkedin.com/in/naoufel-chahid"
            ),
            "isHtml": False,
            "includeSignature": False,
        }
        appels.append(nom)
        return {"success": True, "folderPath": "drafts"}

    monkeypatch.setattr(depot, "thunderbird", appel)
    monkeypatch.setattr(depot, "controler", lambda *_: ("", "drafts"))

    def plan(
        mode,
        version=0,
        droits=None,
        approche="segmentation",
        segments=None,
        cible=None,
        numero=None,
        selection=None,
    ):
        with store.transaction() as db:
            return piloter(
                db,
                settings,
                Commande(
                    mode=mode,
                    version=version,
                    **({"cible": cible, "numero": numero} if cible else {}),
                    options=None
                    if cible
                    else Options(
                        choix=ids if selection is None else selection,
                        campagnes=["c"],
                        approche=approche,
                        segments=segments or {},
                    ),
                ),
                set(ids) if droits is None else droits,
                rows,
            )

    t = datetime(2026, 12, 17, 9, tzinfo=UTC)

    def tick(secondes):
        depot.passage(store, settings, lambda: t + timedelta(seconds=secondes))

    return plan, tick, appels


def test_cadence_brouillons(banc):
    plan, tick, appels = banc
    with pytest.raises(Conflit):
        plan("demarrer", droits={"0"})
    assert not plan("sauver")["actif"]
    tick(0)
    assert not appels
    plan("demarrer", 1)
    for i in range(25):
        tick(i * 600)
        tick(i * 600 + 599)
        assert len(appels) == i + 1
    r = plan("lire")
    assert not r["actif"] and not r["options"]["choix"]
    assert all(x["ecart"] == 600 for x in r["lignes"][1:])
    with pytest.raises(Conflit):
        plan("demarrer", r["version"])


def test_pause_et_perte(banc, monkeypatch):
    plan, tick, appels = banc
    plan("demarrer")
    plan("pause", 1)
    tick(0)
    assert not appels
    plan("demarrer", 2)

    def panne(*args):
        appels.append(1)
        raise TimeoutError()

    monkeypatch.setattr(depot, "deposer", panne)
    with pytest.raises(TimeoutError):
        tick(0)
    tick(1000)
    assert appels == [1] and plan("lire")["verrou"]
    with pytest.raises(Conflit):
        plan("demarrer", plan("lire")["version"])


def test_weekend_et_plafond():
    t = datetime(2026, 12, 18, 9, tzinfo=UTC)
    e = Etat(options=Options(plafond=1), dates={"a": t.timestamp()})
    assert prochaine(e, t) == datetime(
        2026, 12, 21, 9, tzinfo=ZoneInfo("Africa/Casablanca")
    )
    with pytest.raises(ValueError):
        Options(minutes=0)
    with pytest.raises(ValueError):
        Options(debut="10:00", fin="09:00")
    with pytest.raises(ValueError):
        depot.thunderbird("sendMail")
    with pytest.raises(ValueError):
        depot.thunderbird("saveDraft", to="a@example.org")


def test_pas_de_texte_precharge(banc):
    plan, _, _ = banc
    r = plan("lire")
    assert not r["options"]["campagnes"]
    for l in r["lignes"]:
        assert not {"objet", "corps", "adresse", "description"} & l.keys()


def test_refus_espace_et_ne_bloque_pas_le_suivant(banc, monkeypatch):
    plan, tick, appels = banc
    monkeypatch.setattr(depot, "controler", lambda *_: ("Déjà contacté", None))
    plan("demarrer")
    tick(0)
    tick(599)
    assert len(plan("lire")["options"]["choix"]) == 24
    tick(600)
    assert len(plan("lire")["options"]["choix"]) == 23
    assert not appels


def test_pause_pendant_la_redaction(banc, monkeypatch):
    plan, tick, appels = banc

    def suspendre(*args):
        plan("pause", 1)
        return {"refus": "Annulé"}

    monkeypatch.setattr(depot, "preparer", suspendre)
    plan("demarrer")
    tick(0)
    assert not plan("lire")["actif"] and not appels


def test_graphes_brouillons_uniquement(tmp_path):
    from enrich.prospection.graphes_brouillons import configuration

    g, r = configuration("individuelle", tmp_path)
    assert "brouillon_valide" in str(g)
    assert not any("sender" in k or k == "depart_controle" for k in r["nodes"])
    assert {k for k, v in r["nodes"].items() if v["kind"] == "agent"} == {
        "recherche",
        "identification",
        "decision",
        "reviewer",
    }
    assert r["nodes"]["writer"]["kind"] == "script"


def test_examen_humain_sans_depot_et_poursuite(banc, monkeypatch):
    plan, tick, appels = banc
    examen = {
        "objet": "Objet à revoir",
        "corps": "Texte",
        "motifs": [["A"], ["B"], ["C"]],
    }

    def refuser(*args):
        return {
            "refus": "Examen humain",
            "angle": "charges",
            "runs": ["a"],
            "examen": examen,
        }

    monkeypatch.setattr(depot, "preparer", refuser)
    plan("demarrer")
    tick(0)
    etat = plan("lire")
    assert not appels and etat["actif"] and etat["options"]["choix"][0] == "1"
    assert etat["lignes"][0]["examen"] == examen
    assert "examen" not in plan("lire", droits={"1"})["lignes"][0]
    tick(600)
    assert plan("lire")["options"]["choix"][0] == "2"
    assert not appels


def test_choix_approche_obligatoire_uniquement_au_lancement(banc):
    plan, tick, appels = banc
    assert Etat.model_validate({"options": {}}).options.approche is None
    assert not plan("sauver", approche=None)["actif"]
    with pytest.raises(ValueError, match="approche"):
        plan("demarrer", 1, approche=None)
    with pytest.raises(ValueError, match="approche"):
        plan("demarrer", 1, approche="automatique")
    with pytest.raises(ValueError, match="approche"):
        plan("demarrer", 1, approche="operationnelle")
    plan("demarrer", 1, approche="segmentation")
    with pytest.raises(Conflit):
        plan("sauver", 2)
    tick(0)
    etat = plan("lire")
    assert etat["options"]["approche"] == "segmentation"
    assert appels == ["saveDraft"]
    pause = plan("pause", etat["version"])
    assert pause["options"]["approche"] == "segmentation"


def test_examen_identification_sans_angle(banc, monkeypatch):
    plan, tick, appels = banc
    plan("demarrer")

    def examiner(*args):
        return {"refus": "Examen humain · Identification", "runs": ["pilote"]}

    monkeypatch.setattr(depot, "preparer", examiner)
    tick(0)
    tick(599)
    etat = plan("lire")
    assert etat["actif"] and not etat["incident"]
    assert etat["lignes"][0]["motif"] == "Examen humain · Identification"
    assert len(etat["options"]["choix"]) == 24
    tick(600)
    assert len(plan("lire")["options"]["choix"]) == 23
    assert not appels


def test_segment_entreprise_et_droits(banc):
    plan, _, _ = banc
    with pytest.raises(Conflit):
        plan("sauver", segments={"autre": "grande"})
    r = plan("sauver", segments={"soc": "moyenne"})
    assert r["lignes"][0]["effectif"] == 32
    assert r["lignes"][0]["segment"] == "petite"
    assert plan("lire")["options"]["segments"] == {"soc": "moyenne"}
    assert plan("lire", droits=set())["options"]["segments"] == {}


def test_variantes_et_jalon_du_dossier_courant(tmp_path, monkeypatch):
    import json

    from enrich.prospection import brouillons as b

    assert b.variantes_actives(tmp_path) == {"etat": "absente"}
    selection = tmp_path / b.ACTIF
    selection.write_text('{"ids":["P1-A-A","G2-C-A"],"revision":"r"}')
    monkeypatch.setattr(
        b,
        "catalogue_fixe",
        lambda *_: {"revision": "r", "mails": {"P1-A-A": [], "G2-C-A": []}},
    )
    assert b.variantes_actives(tmp_path) == {
        "etat": "active",
        "total": 2,
        "petite": 1,
        "moyenne": 0,
        "grande": 1,
    }
    selection.write_text('{"ids":["M1-B-B"],"revision":"r"}')
    assert b.variantes_actives(tmp_path)["etat"] == "perimee"
    e = Etat(actif=True, options=Options(choix=["a"], campagnes=["c"]))
    instant = datetime.now(UTC)
    dossier = tmp_path / "tmpabc"
    dossier.mkdir()
    plan = {
        "options": e.options.model_dump(mode="json"),
        "instant": instant.isoformat(),
        "fiche": {"id": "a"},
    }
    (dossier / "plan.json").write_text(json.dumps(plan))
    (dossier / "writer.json").touch()
    assert b.etape_observee(tmp_path, e, instant) == "Relecture"
    e.dernier = instant.timestamp()
    assert b.etape_observee(tmp_path, e, instant) is None


@pytest.fixture
def catalogue_test(tmp_path, monkeypatch):
    from enrich.prospection import brouillons as b

    (tmp_path / b.ACTIF).write_text('{"ids":["P1-A-A","P1-A-B"],"revision":"v1"}')
    cat = {
        "revision": "v1",
        "mails": {"P1-A-A": ["A", "B", "C"], "P1-A-B": ["A", "D", "C"]},
        "modeles": {"P1": {"objet": "Objet 0"}},
    }
    monkeypatch.setattr(b, "catalogue_fixe", lambda *_: cat)
    return cat


def test_reprogrammer_examen_pas_exclusion(banc, monkeypatch, catalogue_test):
    plan, tick, appels = banc
    monkeypatch.setattr(
        depot,
        "preparer",
        lambda *_: {"refus": "Examen humain · Identification", "runs": ["a"]},
    )
    plan("demarrer")
    tick(0)
    with pytest.raises(Conflit):
        plan("reprogrammer", 2, droits={"1"}, cible="0")
    r = plan("reprogrammer", 2, cible="0")
    assert r["actif"] and r["options"]["choix"][-1] == "0"
    assert not appels and not r["lignes"][0]["motif"]
    with pytest.raises(Conflit):
        plan("reprogrammer", 2, cible="0")
    monkeypatch.setattr(depot, "controler", lambda *_: ("Déjà contacté", None))
    tick(600)
    with pytest.raises(Conflit):
        plan("reprogrammer", 4, cible="1")


def test_aucun_deuxieme_depot_si_confirmation_absente(banc, monkeypatch):
    plan, tick, _ = banc
    appels = []

    def sans_trace(nom, **kwargs):
        if nom == "searchMessages":
            return {"messages": []}
        appels.append(nom)
        return {"success": True, "folderPath": "drafts"}

    monkeypatch.setattr(depot, "thunderbird", sans_trace)
    monkeypatch.setattr("time.sleep", lambda _: None)
    plan("demarrer")
    with pytest.raises(RuntimeError):
        tick(0)
    tick(900)
    assert appels == ["saveDraft"] and plan("lire")["verrou"]


@pytest.mark.parametrize("perime", [False, True])
def test_validation_humaine_differee(
    banc, monkeypatch, catalogue_test, perime, tmp_path
):
    plan, tick, appels = banc
    versions = [
        {
            "objet": "Objet 0",
            "corps": "Bonjour,\n\n" + "\n\n".join(blocs),
            "decision": {
                "combinaison": cle,
                "angle": "petite",
                "axe": "formation",
                "pattern": "P1",
                "justification": "test",
            },
            "erreurs": [] if i == 0 else ["format"],
        }
        for i, (cle, blocs) in enumerate(catalogue_test["mails"].items())
    ]

    def rejet(*args):
        return {
            "refus": "Examen humain · trois versions refusées",
            "runs": ["p", "i"],
            "examen": {
                "objet": "Objet 0",
                "corps": versions[-1]["corps"],
                "motifs": [["ton"], ["format"]],
                "versions": versions,
            },
        }

    monkeypatch.setattr(depot, "preparer", rejet)
    plan("demarrer", selection=["0"])
    tick(0)
    with pytest.raises(Conflit):
        plan("valider", 2, cible="0", numero=2)
    with pytest.raises(Conflit):
        plan("valider", 2, cible="0", numero=3)
    r = plan("valider", 2, cible="0", numero=1)
    assert not r["actif"] and r["options"]["choix"] == ["0"]
    assert r["lignes"][0]["approuvee"] == 1
    with Store(tmp_path / "test.sqlite").transaction() as db:
        rows = db.execute(
            "SELECT compte,action,numero,combinaison,length(empreinte_texte) FROM decisions_brouillons"
        ).fetchall()
        assert [tuple(r) for r in rows] == [("m", "valider", 1, "P1-A-A", 64)]
    monkeypatch.setattr(depot, "preparer", lambda *_: pytest.fail("réécriture"))
    monkeypatch.setattr(
        depot, "deposer", lambda resultat, dossier: appels.append(resultat["corps"])
    )
    plan("demarrer", 3, selection=["0"])
    tick(599)
    assert not appels
    if perime:
        catalogue_test["revision"] = "v2"
    tick(600)
    assert appels == ([] if perime else [versions[0]["corps"]])
    assert ("date" in plan("lire")["lignes"][0]) is not perime


def test_ancien_refus_effectif_redevient_disponible_sans_relance(banc, monkeypatch):
    from enrich.prospection.brouillons import TAILLE_INCONNUE

    plan, tick, appels = banc
    monkeypatch.setattr(
        depot, "preparer", lambda *_: {"refus": TAILLE_INCONNUE, "runs": ["p", "i"]}
    )
    plan("demarrer", selection=["0", "1"])
    tick(0)
    r = plan("lire")
    assert r["options"]["choix"] == ["1"]
    assert not r["lignes"][0]["motif"] and not r["lignes"][0].get("reprogrammable")
    assert not appels
