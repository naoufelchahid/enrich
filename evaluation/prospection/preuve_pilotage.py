"""Extraire les références de recette sans inclure le contenu des messages."""

import json
import sqlite3
from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path

from .preuve_reprise import verifier


def extraire(dossier):
    resultat = verifier(dossier)
    premier = json.loads((dossier / "pilotage.ndjson").read_text().splitlines()[-1])
    choix = json.loads((dossier / "choix.json").read_text())
    prise = json.loads((dossier / "prise.json").read_text())
    if premier["status"]["terminalResult"]["status"] != "succeeded" or resultat[
        "ordre"
    ][:5] != ["lire_journal", "lire_plan", "choisir", "reserver", "transmettre"]:
        raise ValueError("Pilotage incomplet")
    with closing(
        sqlite3.connect(
            (dossier / "simulation.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        db.row_factory = sqlite3.Row
        (selection,) = db.execute("SELECT * FROM pr_selections")
        (parcours,) = db.execute("SELECT * FROM pr_parcours")
        (place,) = db.execute("SELECT * FROM pr_creneaux")
        if (
            selection["personne"],
            selection["generation"],
            selection["date"],
            selection["statut"],
        ) != (choix["personne"], choix["generation"], choix["date"], "Envoyé"):
            raise ValueError("Sélection modifiée")
        if (
            prise["parcours_id"],
            prise["cle"],
            prise["selection_id"],
            prise["personne_id"],
        ) != (
            parcours["id"],
            parcours["execution"],
            selection["operation"],
            selection["personne"],
        ):
            raise ValueError("Passage incohérent")
        resultat["graphes"].insert(0, premier["runId"])
        if list(dossier.glob("*.run")):
            etapes = db.execute(
                "SELECT * FROM pr_etapes WHERE noeud IN ('individuel','pilotage') ORDER BY rowid"
            ).fetchall()
            if [e["run"] for e in etapes] != resultat["graphes"] or any(
                e["etat"] != "terminee"
                or (dossier / (e["cle"] + ".run")).read_text() != e["run"]
                or json.loads(e["resultat"])
                != json.loads((dossier / (e["run"] + ".retour")).read_text())
                for e in etapes
            ):
                raise ValueError("Reprise worker incomplète")
            retour = json.loads(etapes[1]["resultat"])
            if (retour["revision"], retour["references"]) != (
                parcours["revision"],
                [resultat["reference"]],
            ):
                raise ValueError("Preuve fournisseur perdue")
            resultat["reprises_worker"] = [
                {"operation": e["operation"], "secondes": round(e["duree"], 3)}
                for e in etapes
            ]
        resultat.update(
            version_plan=place["version"],
            fuseau=place["fuseau"],
            statut_initial=choix["statut"],
            statut_final=selection["statut"],
            generation=selection["generation"],
        )
    return resultat


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("dossier", type=Path)
    print(
        json.dumps(extraire(parser.parse_args().dossier), ensure_ascii=False, indent=2)
    )
