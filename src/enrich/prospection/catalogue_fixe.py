"""Catalogue de textes fixes, validation explicite et routage par combinaison."""

import hashlib
import json
import subprocess

from pydantic import Field

from .enveloppes import Ferme
from .ressources_brouillons import PREFIXES

DOSSIER = "specs/003-prospection-ia/selection"
ACTIF = "selection-active.json"
VARIANTES = {
    "P": ["Mécanismes", "Fiabilité", "Transmission"],
    "M": ["Compétitivité", "Croissance", "Maturité"],
    "G": ["Contexte", "Singularité", "Esprit critique"],
}


class Choix(Ferme):
    combinaison: str = Field(pattern=r"^SEC[0-9]{2}-(?:P[1-4]|[MG][1-5])-[ABC]$")
    justification: str = Field(min_length=1, max_length=240)


def catalogue_fixe(repo, commit):
    def blocs(nom):
        texte = subprocess.check_output(
            ["git", "-C", str(repo), "show", f"{commit}:{DOSSIER}/{nom}.txt"],
            text=True,
        )
        return [b.splitlines() for b in texte.strip().split("\n\n")]

    modeles, secteurs, mails = {}, {}, {}
    for entete, objet, p1, p3, p4 in blocs("modeles"):
        code, titre = entete.split("|")
        modeles[code] = {"titre": titre, "objet": objet, "p1": p1, "p3": p3, "p4": p4}
    for entete, *paragraphes in blocs("secteurs"):
        cle, nom, alias = entete.split("|")
        secteurs[cle] = {"nom": nom, "alias": alias.split(",") if alias else []}
        if len(paragraphes) != 9:
            raise ValueError(cle)
        for code in modeles:
            i = "PMG".index(code[0]) * 3
            for lettre, p2 in zip("ABC", paragraphes[i : i + 3], strict=True):
                mails[f"{cle}-{code}-{lettre}"] = p2
    catalogue = {
        "modeles": modeles,
        "secteurs": secteurs,
        "mails": mails,
        "variantes": VARIANTES,
    }
    revision = hashlib.sha256(
        json.dumps(catalogue, sort_keys=True).encode()
    ).hexdigest()
    return dict(catalogue, revision=revision)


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


def proposer(catalogue, secteur, impose, exclus):
    noms = catalogue["secteurs"]
    connus = {
        k
        for k, v in noms.items()
        if (secteur or "").strip().casefold()
        in {a.casefold() for a in [v["nom"], *v["alias"]]}
    }
    options = {}
    for cle, texte in catalogue["mails"].items():
        sec, code, _ = cle.split("-")
        if cle in exclus or (impose and not code.startswith(PREFIXES[impose])):
            continue
        if connus and sec not in connus and sec != "SEC00":
            continue
        options[cle] = texte
    if connus and any(not k.startswith("SEC00-") for k in options):
        options = {k: v for k, v in options.items() if not k.startswith("SEC00-")}
    return options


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
        raise ValueError("Structure incompatible avec la sélection sectorielle")
    ouvrir.update(name="writer", worker="writer.script@1")
    runtime["nodes"]["writer"] = runtime["nodes"].pop("ouvrir")
    for nom in ("auteur", "entree_writer", "sortie_writer"):
        del runtime["nodes"][nom]
    apres["children"] = [ouvrir, roles["otherwise"]]
    cycle["children"] = [entree, controle, correction]
    boucle["maxIterations"] = 3
    racine["children"] = [collecte, boucle, validation, fin]
