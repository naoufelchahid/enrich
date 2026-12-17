"""Banc isolé. Perdre chaque accusé de lancement, retrouver le run au réveil suivant."""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from enrich.worker import reprendre_graphes

from .banc import OUT, Banc


class Transport:
    def __init__(self, journal):
        self.journal = journal

    def submit(self, cle, entree):
        individuel = "phase" not in entree
        nom = (
            "trace"
            if individuel
            else "pilotage"
            if entree["phase"] == "debut"
            else "retour"
        )
        graphe = "/graphe" if individuel else "/pilotage"
        donnees = {"task": "sonde"}
        if individuel:
            if json.loads((OUT / "prise.json").read_text()) != entree:
                raise ValueError("Transmission non confirmée")
            donnees.update(persona_valide="", recherche_valide="")
        path = Path("/tmp/input.json")
        path.write_text(json.dumps(donnees))
        args = [
            "zeroshot",
            "run",
            "--title",
            nom,
            "--workspace",
            "--cwd",
            "/tmp/workspace",
            "--no-environment",
            "--graph",
            graphe + "/graph.json",
            "--runtime-config",
            graphe + "/runtime.json",
            "--input",
            str(path),
        ]
        subprocess.run([*args, "--validate-only"], check=True)
        debut = monotonic()
        trace = OUT / (nom + ".ndjson")
        with trace.open("x") as f:
            subprocess.run(args, stdout=f, timeout=420, check=True)
        fin = json.loads(trace.read_text().splitlines()[-1])
        if fin["status"]["terminalResult"]["status"] != "succeeded":
            raise ValueError(nom)
        retour = dict(entree, duree=monotonic() - debut, references=[])
        if individuel:
            with self.journal.store.transaction() as db:
                p = db.execute(
                    "SELECT * FROM pr_parcours WHERE execution=?", (cle,)
                ).fetchone()
            preuve = json.loads((OUT / "sortie-sender.json").read_text())
            retour.update(
                etat=p["etape"],
                motif=p["motif"],
                revision=p["revision"],
                references=[preuve["tentative"]["reference_fournisseur"]],
            )
        (OUT / (cle + ".run")).write_text(fin["runId"])
        (OUT / (fin["runId"] + ".retour")).write_text(json.dumps(retour))
        raise TimeoutError()

    def lookup(self, cle):
        return (OUT / (cle + ".run")).read_text()

    def observe(self, run):
        return json.loads((OUT / (run + ".retour")).read_text())


if __name__ == "__main__":
    j = Banc("sonde").journal
    port = Transport(j)
    reprendre_graphes(
        j,
        {"individuel": port, "pilotage": port},
        datetime(2026, 12, 16, 10, tzinfo=UTC).timestamp(),
        espace="w",
    )
