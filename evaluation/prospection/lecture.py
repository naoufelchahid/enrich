"""Dossiers SC-002. Aucune réponse métier n’est générée."""

import csv
import json
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from enrich.prospection.message import assembler, relecture
from enrich.prospection.redaction import ReviewerResult, WriterInput, WriterResult

from .catalogue import charger
from .scenarios import reviewer
from .writer import masquer, verifier


def ecrire(path, entete, lignes):
    with path.open("x", encoding="utf-8-sig", newline="") as fichier:
        table = csv.writer(fichier, delimiter=";", lineterminator="\n")
        table.writerow(entete)
        table.writerows(lignes)


def preparer(traces, dest):
    catalogue = charger()
    dossiers = {}
    for angle in ("capacite", "ventes", "charges", "valeur"):
        for niveau in "ABC":
            nom = angle + "-" + niveau
            c = catalogue["writer", nom]
            t = json.loads((traces / "writer" / (nom + ".json")).read_text())
            if t["entree"] != c.entree() or t["sortie"]["etat"] != "ok":
                raise ValueError(nom)
            r = t["sortie"]["resultat"]
            verifier(c, r)
            ctx = WriterInput.model_validate(c.fixture["donnees"])
            m, erreurs = assembler(
                ctx,
                WriterResult.model_validate(r),
                c.fixture["parcours_id"],
                c.fixture["revision"],
                "contact@example.org",
                ctx.expediteur.nom,
                "reviewer-v1",
            )
            if erreurs:
                raise ValueError(erreurs)
            controle = reviewer(relecture(ctx, m).model_dump())
            if (
                ReviewerResult.model_validate(controle["resultat"]).verdict
                != "accepted"
            ):
                raise ValueError(nom)
            b = ctx.brief_commercial
            question = r["structure_commerciale"]["appel_action"]
            demande = {"A": "presentation", "B": "pertinence", "C": "orientation"}[
                niveau
            ]
            if (
                b.angle_retenu,
                b.niveau_personnalisation,
                b.directives.type_appel_action,
            ) != (angle, niveau, demande):
                raise ValueError(nom)
            dossiers[nom] = {
                "empreinte": m["empreinte"],
                "processus": b.proposition.processus_metier,
                "benefice": b.benefice_principal,
                "suite": demande,
                "corps": masquer(r),
                "question": question,
            }
    dest.mkdir()
    cle = {}
    for lecteur in ("lecteur-1", "lecteur-2"):
        base = dest / lecteur
        base.mkdir()
        ordre = sorted(
            dossiers,
            key=lambda k: sha256(
                (lecteur + dossiers[k]["empreinte"]).encode()
            ).digest(),
        )
        codes = {f"M{i:02}": nom for i, nom in enumerate(ordre, 1)}
        cle[lecteur] = codes
        ecrire(
            base / "1-corps.csv",
            ["Code", "Corps", "Processus de l’entrée à la décision", "Bénéfice"],
            [(code, dossiers[nom]["corps"], "", "") for code, nom in codes.items()],
        )
        ecrire(
            base / "2-demandes.csv",
            ["Code", "Demande", "Suite attendue"],
            [(code, dossiers[nom]["question"], "") for code, nom in codes.items()],
        )
    cle["dossiers"] = dossiers
    (dest / "cle-interne.json").write_text(
        json.dumps(cle, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("traces", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    preparer(args.traces, args.dest)
