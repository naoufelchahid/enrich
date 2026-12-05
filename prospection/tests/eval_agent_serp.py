"""Recette réelle T014 via Codex Server App et transport Apify simulé."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from prospection.collecte import Apify
from prospection.couverture.agent_serp import AgentSerp, VERSION_INSTRUCTIONS
from prospection.couverture.domaines import resoudre


def fiche(ref, nom="Atlas", ville="El Jadida"):
    return {"id": ref, "nom": nom, "ville": ville, "activite": "Transport",
            "fiche": f"https://kerix.net/fr/annuaire-entreprise/{ref}.html"}


def source(titre, extrait, url="https://atlas.ma/"):
    return {"title": titre, "description": extrait, "url": url}


def cas_recette():
    atlas = fiche("A")
    officiel = source("Site officiel d’Atlas", "Atlas assure le transport à El Jadida.")
    transit = source("Bienvenue", "Site officiel d’Atlas Transit. Transport à El Jadida.")
    salon = source("Salon Atlas — site officiel", "Atlas, entreprise de transport à El Jadida, expose au salon.")
    exposant = source("Salon du Transport | Atlas", "Fiche exposant, transport à El Jadida.",
                      "https://salon.example/exposants/atlas")
    sans_preuve = (None, "preuves_insuffisantes")
    confirme = ("atlas.ma", "confirme")
    yield "titulaire Atlas", [atlas], [officiel], [confirme]
    yield "titulaire Atlas Transit sur atlas.ma", [atlas], [transit], [sans_preuve]
    yield "titulaire Salon Atlas sur atlas.ma", [atlas], [salon], [sans_preuve]
    yield "fiche exposant seule sans lien", [atlas], [exposant], [sans_preuve]
    yield "fiche puis officiel", [atlas], [exposant, officiel], [confirme]
    yield "officiel puis fiche", [atlas], [officiel, exposant], [confirme]
    for nom, separateur in (("tiret", " – "), ("Lien", ". Lien : ")):
        renvoi = dict(exposant, description=exposant["description"]
                      + f" Site officiel d’Atlas{separateur}https://atlas.ma/")
        yield f"fiche avec {nom}", [atlas], [renvoi], [confirme]
        yield f"fiche avec {nom} puis officiel", [atlas], [renvoi, officiel], [confirme]
        yield f"officiel puis fiche avec {nom}", [atlas], [officiel, renvoi], [confirme]
    renvoi_dns = dict(exposant, description=exposant["description"] + " Site officiel d’Atlas. Lien : atlas.ma")
    yield "fiche avec Lien et domaine sans schéma", [atlas], [renvoi_dns], [confirme]
    autre = fiche("B", "Atlas El", "Jadida")
    direct = source("Atlas | Accueil", "Atlas El — Site officiel. Transport à Jadida.")
    yield "requête commune, Atlas El titulaire", [atlas, autre], [direct], [sans_preuve, confirme]
    yield "requête commune, Atlas titulaire", [atlas, autre], [officiel], [confirme, sans_preuve]
    ambigu = source("Atlas | Site officiel", "Transport à El Jadida. La fiche ne distingue pas les deux sociétés Atlas.")
    yield "deux fiches indissociables", [atlas, fiche("B")], [ambigu], [(None, "ambigu")] * 2


def executer(cas):
    nom, fiches, resultats, attendus = cas
    agent = AgentSerp()
    fournisseur = Apify("jeton-de-recette")
    terme = "Atlas El Jadida Transport"
    run = {"id": "run-recette", "defaultDatasetId": "dataset-recette", "status": "SUCCEEDED"}

    def appeler(chemin, entree=None):
        if entree is not None:
            assert len(entree["queries"].splitlines()) == 1
            assert parse_qs(urlsplit(entree["queries"]).query)["q"] == [terme]
            return {"data": run}
        assert urlsplit(chemin).path == "datasets/dataset-recette/items"
        if parse_qs(urlsplit(chemin).query)["offset"] == ["0"]:
            return [{"searchQuery": {"term": terme}, "organicResults": resultats}]
        return []

    with closing(sqlite3.connect(":memory:")) as base, patch.object(fournisseur, "appeler", side_effect=appeler):
        dossiers = resoudre(base, {"identifiant": "recette-t014"}, fiches, fournisseur, agent=agent)
        trace = base.execute("SELECT sortie, incident, detail FROM evaluations_serp").fetchall()

    def conforme(dossier, attendu):
        decision = dossier["preuve"].get("decision", {})
        domaine, verdict = attendu
        if (dossier["domaine"], decision.get("verdict")) != attendu or dossier["personne"] is not None:
            return False
        if verdict != "confirme":
            return dossier["prochaine_action"] is None
        sources = dossier["preuve"]["sources"]
        source_valable = any(
            (ligne["titre"] == "Site officiel d’Atlas"
             or domaine in ligne["extrait"] or nom == "requête commune, Atlas El titulaire")
            for ligne in sources
        )
        return source_valable and dossier["prochaine_action"] == "rechercher_personne"

    succes = all(conforme(dossiers[f["id"]], attendu) for f, attendu in zip(fiches, attendus))
    return {"cas": nom, "reussi": succes, "attendu": attendus, "journal": trace}


def main():
    with ThreadPoolExecutor(max_workers=4) as groupe:
        rapports = list(groupe.map(executer, cas_recette()))
    print(json.dumps({"modele": AgentSerp().modele, "version_instructions": VERSION_INSTRUCTIONS,
                      "cas": rapports}, ensure_ascii=False, indent=2))
    return int(not all(rapport["reussi"] for rapport in rapports))


if __name__ == "__main__":
    raise SystemExit(main())
