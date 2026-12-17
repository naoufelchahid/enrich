import pytest

from enrich.prospection.historique import Thunderbird, domaine


def test_frontiere():
    assert domaine("a@PasAtlas.ma", ["atlas.ma"])
    for adresse in ("a@Atlas.MA", "a@www.atlas.ma"):
        assert domaine(adresse, ["ATLAS.ma"]) is False
    assert domaine("a@a.ma", None) is None


@pytest.mark.parametrize("champ", ["to", "cc", "bcc", "raw"])
def test_ancien(champ):
    lus = []

    def lire(d, o):
        lus.append((d, o))
        m = {"id": str(o), "to": "autre@example.org", "cc": "", "bcc": ""}
        if d == "ancien" and o:
            m[champ] = (
                "Bcc: " if champ == "raw" else ""
            ) + '"Nom, Prénom" <A@EXAMPLE.org>'
        return {"messages": [m], "hasMore": o == 0, "truncated": False, "version": 1}

    inventaire = {"ancien", "nouveau"}
    assert (
        Thunderbird(inventaire, lambda: inventaire, lire).absent("a@example.org")
        is False
    )
    assert ("ancien", 1) in lus


@pytest.mark.parametrize(
    "cause",
    ["tronque", "absent", "instable", "repetition", "illisible", "erreur", "ok"],
)
def test_prudence(cause):
    def lire(d, o):
        if cause == "erreur":
            raise OSError()
        return {
            "version": o if cause == "instable" else 1,
            "hasMore": o == 0,
            "truncated": cause == "tronque",
            "messages": [
                {
                    "id": "x" if cause == "repetition" else str(o),
                    "to": None if cause == "illisible" else "aa@example.org",
                    "cc": "",
                    "bcc": "",
                }
            ],
        }

    assert Thunderbird(
        {"d"}, lambda: set() if cause == "absent" else {"d"}, lire
    ).absent("a@example.org") is (True if cause == "ok" else None)
