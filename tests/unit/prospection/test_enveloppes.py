import pytest
from pydantic import ValidationError

from enrich.prospection.entree import valider
from enrich.prospection.enveloppes import Ferme
from enrich.prospection.journal import Journal
from enrich.prospection.sortie import controler
from enrich.storage import Store


class Exemple(Ferme):
    valeur: int


def test_strict(tmp_path):
    j = Journal(Store(tmp_path / "db"))
    ref = j.reserver("a", "w", "p", "s", "e", 1)
    base = {"parcours_id": "a", "revision": 1, "role": "writer"}
    for data in [{"valeur": True}, {"valeur": "1"}, {"valeur": 1, "autre": 1}]:
        with pytest.raises(ValidationError):
            valider(j, ref, "writer", Exemple, dict(**base, donnees=data))
    assert (
        valider(
            j, ref, "writer", Exemple, dict(**base, donnees={"valeur": 1})
        ).donnees.valeur
        == 1
    )

    def verifier(raw, n=0, **kw):
        return controler(
            Journal(j.store), ref, "writer", "op", Exemple, raw, n, version=3, **kw
        )

    out = dict(**base, etat="ok", motif=None, resultat={"valeur": 1})
    assert verifier(dict(out, revision=2))["etat"] == "examen"
    assert verifier(out)["etat"] == "ok"
    assert verifier("{", effet_possible=True)["etat"] == "rapprocher"
    for n in [0, 0, 1, 2]:
        a = verifier(dict(out, extra=True), n)
        if n < 2:
            assert a["numero_correction_format"] == n + 1 and a["outils"] == []
        else:
            assert a["etat"] == "examen"


def test_reparations_natives(tmp_path):
    from enrich.prospection.reports import dernier

    j = Journal(Store(tmp_path / "db"))
    ref = j.reserver("a", "w", "p", "s", "e", 1)
    rep = controler(j, ref, "writer", "op", Exemple, "{", 0, tours_natifs=3)
    assert rep["etat"] == "examen"
    assert dernier(j, "a")["etape"] == "examen"
