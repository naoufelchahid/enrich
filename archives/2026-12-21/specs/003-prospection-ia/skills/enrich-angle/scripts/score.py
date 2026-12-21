"""Classe les tâches proposées sans inférer la qualité de leurs preuves."""
import hashlib
import json
import sys

ANGLES = ("capacite", "ventes", "charges", "valeur")


def choisir(candidats, *, parcours_id=None):
    if not isinstance(candidats, list):
        raise ValueError("Liste de candidats attendue")
    classes = []
    for c in candidats:
        if not isinstance(c, dict) or c.get("angle") not in ANGLES:
            raise ValueError("Angle inconnu")
        if not isinstance(c.get("tache"), str) or not c["tache"].strip():
            raise ValueError("Tâche absente")
        notes = [c.get(k) for k in ("appui", "lien")]
        if any(type(n) is not int or n not in range(3) for n in notes):
            raise ValueError("Notes entières attendues de 0 à 2")
        h = c.get("hypotheses")
        if (not isinstance(h, list)
                or any(not isinstance(x, str) or not x.strip() for x in h)
                or len({x.strip().casefold() for x in h}) != len(h)):
            raise ValueError("Liste d’hypothèses distinctes attendue")
        poste = c.get("pertinence_poste", "inconnue")
        besoin = c.get("besoin_ia", "inconnu")
        if poste not in (None, "pertinente", "inconnue", "incompatible"):
            raise ValueError("Pertinence du poste invalide")
        if besoin not in (None, "documente", "inconnu", "deja_couvert", "incompatible"):
            raise ValueError("État du besoin IA invalide")
        if poste == "incompatible" or besoin in ("deja_couvert", "incompatible"):
            continue
        if min(notes):
            classes.append({**c, "score": sum(notes)})
    if not classes:
        return None

    def rang(candidat):
        return (-candidat["score"], len(candidat["hypotheses"]))

    meilleur = min(map(rang, classes))
    finalistes = [c for c in classes if rang(c) == meilleur]
    angles = {c["angle"] for c in finalistes}
    if len(angles) == 1:
        return finalistes[0]
    if not isinstance(parcours_id, str) or not parcours_id.strip():
        raise ValueError("parcours_id requis pour départager les angles")

    # Une clé par angle, même si plusieurs tâches représentent le même bénéfice.
    def cle(angle):
        return hashlib.sha256(f"{parcours_id}:{angle}".encode()).digest()

    retenu = min(angles, key=cle)
    return next(c for c in finalistes if c["angle"] == retenu)


if __name__ == "__main__":
    try:
        entree = json.load(sys.stdin)
        if isinstance(entree, dict):
            resultat = choisir(entree.get("candidats"), parcours_id=entree.get("parcours_id"))
        else:
            resultat = choisir(entree)
        print(json.dumps(resultat, ensure_ascii=False))
    except ValueError as exc:
        sys.exit(str(exc))
