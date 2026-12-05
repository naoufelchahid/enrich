"""Vérificateur local du profil Zeroshot de préparation des brouillons."""
import json
import re
import sys


def verifier_chemin(etat, chemin):
    if chemin.startswith("/recherche/"):
        indice = re.fullmatch(r"/recherche/faits/(0|[1-9][0-9]*)/fait", chemin)
        if not indice or not etat["recherche"]["faits"][int(indice[1])]["fait"].strip():
            raise ValueError("Fait de recherche absent")
        return
    if not chemin.startswith("/"):
        raise ValueError("Chemin de profil invalide")
    valeur = etat["entree"]["profil"]
    for segment in chemin[1:].split("/"):
        cle = segment.replace("~1", "/").replace("~0", "~")
        if isinstance(valeur, list):
            if not re.fullmatch(r"0|[1-9][0-9]*", cle):
                raise ValueError("Indice invalide")
            valeur = valeur[int(cle)]
        else:
            valeur = valeur[cle]


def controler(etat):
    version = etat["version"]
    revue = etat["revue"]
    if type(version) is not int or not 1 <= version <= 3:
        raise ValueError("Version de brouillon invalide")
    if revue["verdict"] not in {"approuve", "a_corriger", "bloque"}:
        raise ValueError("Verdict éditorial inconnu")
    try:
        brouillon = etat["brouillon"]
        preuves = brouillon["preuves"]
        if not isinstance(preuves, list) or not preuves or not all(brouillon[k].strip() for k in ("objet", "corps")):
            raise ValueError("Brouillon incomplet")
        for preuve in preuves:
            verifier_chemin(etat, preuve["chemin"])
    except (KeyError, IndexError, ValueError, TypeError, AttributeError):
        revue.update(verdict="a_corriger", motif="Brouillon incomplet ou chemin de preuve invalide")
    revue["version"] = version
    if version == 3 and revue["verdict"] == "a_corriger":
        return "corrections_epuisees"
    return revue["verdict"]


if __name__ == "__main__":
    etat = json.loads(json.load(sys.stdin)["etat"])
    verdict = controler(etat)
    json.dump({"output": {"etat": json.dumps(etat, ensure_ascii=False)},
               "signals": {"verdict": verdict}, "diagnostic": None}, sys.stdout)
