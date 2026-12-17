"""Vérifier les deux fins de graphe et la preuve locale sans exporter la validation."""

import json
import sqlite3
from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path

from enrich.prospection.message import empreinte
from enrich.prospection.sender import fiche


def verifier(dossier):
    def lire(nom):
        return json.loads((dossier / nom).read_text())

    def lignes(nom):
        return [json.loads(x) for x in (dossier / nom).read_text().splitlines()]

    runs = []
    for nom in ("trace.ndjson", "retour.ndjson"):
        fin = lignes(nom)[-1]
        if fin["status"]["terminalResult"]["status"] != "succeeded":
            raise ValueError(nom)
        runs.append(fin["runId"])
    if lire("isolation.json") != {
        "reseau_externe": False,
        "configuration_personnelle": False,
    }:
        raise ValueError("Isolation")
    appels = lignes("appels.jsonl")
    tours = lignes("tours.jsonl")
    if (
        len(appels) != 1
        or len({t["session"] for t in tours}) != len(tours)
        or any(set(t["tools"]) - {"message_user"} for t in tours)
    ):
        raise ValueError("Appels ou sessions")
    with closing(
        sqlite3.connect(
            (dossier / "simulation.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        db.row_factory = sqlite3.Row
        (p,) = db.execute("SELECT * FROM pr_parcours")
        (a,) = db.execute("SELECT * FROM pr_tentatives")
        (op,) = db.execute(
            "SELECT operation FROM pr_reports WHERE accuse IS NOT NULL"
        ).fetchone()
        m = json.loads(
            db.execute(
                "SELECT message FROM pr_messages WHERE validation_id=?",
                (a["validation"],),
            ).fetchone()[0]
        )
        f = fiche(db, a["id"])
        if (
            p["actif"]
            or p["report"] != "reussie"
            or not a["engagement"]
            or not a["place"]
            or f.synchronisation.synchronisation_twenty != "reussie"
        ):
            raise ValueError("Journal incomplet")
        if (empreinte(m), a["correlation"]) != (
            appels[0]["empreinte"],
            appels[0]["correlation"],
        ) or f.identification.empreinte_message != empreinte(m):
            raise ValueError("Message modifié")
        event = lire("report-" + op + ".json")
        if (
            json.loads(event["resultat"]) != lire("sender.json")["resultat"]
            or event["tentative"] != a["id"]
        ):
            raise ValueError("Report discordant")
        return {
            "graphes": runs,
            "sessions": len(tours),
            "appels_simules": len(appels),
            "tentative": a["id"],
            "reference": f.tentative.reference_fournisseur,
            "motif": event["motif"],
            "operation": op,
            "report": p["report"],
            "actif": bool(p["actif"]),
            "empreinte": empreinte(m),
            "ordre": (dossier / "ordre.txt").read_text().splitlines(),
        }


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("dossier", type=Path)
    print(
        json.dumps(verifier(parser.parse_args().dossier), ensure_ascii=False, indent=2)
    )
