"""Rejoue les contrôles sur les sorties fictives archivées, sans réseau."""

import json
from pathlib import Path

DOSSIER = Path(__file__).parent


def lire(nom):
    return json.loads((DOSSIER / nom).read_text())


def mesurer(nom, profils):
    textes = lire(nom + ".json")
    assert [r["id"] for r in textes] == [r[0] for r in profils]
    mesures = []
    for r, profil in zip(textes, profils, strict=True):
        objet, corps = r["objet"], r["corps"]
        contenu = (objet + " " + corps).casefold()
        appel = "15 minutes" in contenu
        audit = "audit sans engagement" in contenu
        mesures.append(
            {
                "forme": 3 <= len(objet.split()) <= 9
                and 90 <= len(corps.split()) <= 150
                and corps.count("?") <= 2,
                "agent_ia": "agent ia" in contenu,
                "invitation_unique": appel != audit,
                "appel": appel,
                "audit": audit,
                "shadow_hors_transformation": "shadow ai" in contenu
                and profil[-1] != "transformation",
                "shadow": "shadow ai" in contenu,
            }
        )
    return {cle: sum(m[cle] for m in mesures) for cle in mesures[0]}


if __name__ == "__main__":
    cas = lire("../profils_editoriaux.json")
    for version in ("baseline", "minimal", "structure", "final"):
        print(version, mesurer(version, cas[:8] if version == "minimal" else cas))
