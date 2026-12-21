"""Catalogue de textes fixes, validation explicite et routage par combinaison."""

import hashlib
import subprocess

from .ressources_brouillons import PREFIXES

DOSSIER = "specs/003-prospection-ia/selection"
ACTIF = "selection-active.json"


def catalogue_fixe(repo, commit):
    texte = subprocess.check_output(
        ["git", "-C", str(repo), "show", f"{commit}:{DOSSIER}/modeles.txt"], text=True
    )
    modeles = {}
    mails = {}
    for bloc in texte.strip().split("\n\n"):
        entete, objet, a, b, c, x, y, z, invitation = bloc.splitlines()
        code, titre, sujets, methodes = entete.split("|")
        accroches = dict(zip("ABC", (a, b, c), strict=True))
        offres = dict(zip("ABC", (x, y, z), strict=True))
        modeles[code] = {
            "angles": dict(zip("ABC", sujets.split(","), strict=True)),
            "methodes": dict(zip("ABC", methodes.split(","), strict=True)),
            "titre": titre,
            "objet": objet,
            "accroches": accroches,
            "offres": offres,
            "invitation": invitation,
        }
        for i, accroche in accroches.items():
            for j, offre in offres.items():
                mails[f"{code}-{i}-{j}"] = [accroche, offre, invitation]
    revision = hashlib.sha256(texte.encode()).hexdigest()
    return {"modeles": modeles, "mails": mails, "revision": revision}


def valider_selection(catalogue, selection):
    ids = selection["ids"]
    if (
        selection["revision"] != catalogue["revision"]
        or not isinstance(ids, list)
        or not ids
        or len(ids) != len(set(ids))
        or not set(ids) <= catalogue["mails"].keys()
    ):
        raise ValueError("Sélection absente ou périmée. Vérifiez le comparateur.")
    return ids


def proposer(catalogue, impose, exclus):
    return [
        cle
        for cle in catalogue["mails"]
        if cle not in exclus and (not impose or cle.startswith(PREFIXES[impose]))
    ]


def boucle_fixe(g, runtime):
    """À chaque refus, revenir au décideur. Le Writer assemble sans modèle génératif."""
    racine = g["root"]
    collecte, entree, controle = racine["children"]
    apres = controle["otherwise"]
    apres = apres["children"][1]["otherwise"]
    apres = apres["children"][1]["otherwise"]
    ouvrir, suite = apres["children"]
    boucle, validation, fin = suite["otherwise"]["children"]
    cycle = boucle["body"]
    _, roles, correction = cycle["children"]
    if (ouvrir["name"], roles["name"], correction["name"]) != (
        "ouvrir",
        "role_redaction",
        "correction",
    ):
        raise ValueError("Structure incompatible avec la sélection de messages")
    ouvrir.update(name="writer", worker="writer.script@1")
    runtime["nodes"]["writer"] = runtime["nodes"].pop("ouvrir")
    for nom in ("auteur", "entree_writer", "sortie_writer"):
        del runtime["nodes"][nom]
    apres["children"] = [ouvrir, roles["otherwise"]]
    cycle["children"] = [entree, controle, correction]
    boucle["maxIterations"] = 3
    racine["children"] = [collecte, boucle, validation, fin]
