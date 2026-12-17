"""Extraire les deux parcours de recette sans exporter les jetons ou les dossiers."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from enrich.prospection.journal import Reference
from enrich.prospection.validation import resoudre_validation


def preuve(dossier, nb):
    fin = json.loads((dossier / "trace.ndjson").read_text().splitlines()[-1])
    if fin["status"]["terminalResult"]["status"] != "succeeded":
        raise ValueError("Exécution inachevée")
    tours = [json.loads(l) for l in (dossier / "tours.jsonl").read_text().splitlines()]
    sessions = {t["session"] for t in tours}
    complet = (dossier / "retour.ndjson").exists()
    supplement = 2 if complet else 0
    if not (len(tours) == len(sessions) == 4 + 2 * nb + supplement and all(sessions)):
        raise ValueError("Session absente, partagée ou réutilisée")
    if any(set(t["tools"]) - {"message_user"} for t in tours):
        raise ValueError("Outil inattendu")
    ordre = (dossier / "ordre.txt").read_text().splitlines()
    if complet:
        from .preuve_reprise import verifier

        journal = verifier(dossier)
    elif ordre[-2:] != ["sender_simule", "validation_resolue"]:
        raise ValueError("Validation non résolue")
    with closing(
        sqlite3.connect(
            (dossier / "simulation.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        db.row_factory = sqlite3.Row
        p = db.execute("SELECT * FROM pr_parcours").fetchone()
        ref = Reference(p["id"], p["revision"], p["generation"], p["execution"])
        if complet:
            m = json.loads(
                db.execute(
                    "SELECT message FROM pr_messages WHERE validation_id=?",
                    (p["validation"],),
                ).fetchone()[0]
            )
            if journal["empreinte"] != m["empreinte"]:
                raise ValueError("Validation incohérente")
        else:
            m = resoudre_validation(db, ref, p["validation"])
        if m["version"] != nb or p["transmission"] != (
            "accepte" if complet else "aucune"
        ):
            raise ValueError("Version ou transmission inattendue")
        versions = []
        for r in db.execute("SELECT * FROM pr_messages ORDER BY version"):
            message = json.loads(r["message"])
            if bool(r["validation_id"]) != (r["version"] == nb):
                raise ValueError("Validation sur la mauvaise version")
            versions.append(
                {
                    "version": r["version"],
                    "verdict": r["verdict"],
                    "observations": json.loads(r["observations"]),
                    "empreinte": message["empreinte"],
                    "controles": message["controles"],
                }
            )
    if [v["verdict"] for v in versions] != ["rejected"] * (nb - 1) + ["accepted"]:
        raise ValueError("Séquence de verdicts incohérente")
    return {
        "execution": fin["runId"],
        "simulation": True,
        "etat": "succeeded",
        "sessions": len(sessions),
        "isolation": json.loads((dossier / "isolation.json").read_text()),
        "ordre": ordre,
        "versions": versions,
        "transmission": p["transmission"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("site", type=Path)
    parser.add_argument("linkedin", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            [preuve(args.site, 1), preuve(args.linkedin, 2)],
            ensure_ascii=False,
            indent=2,
        )
    )
