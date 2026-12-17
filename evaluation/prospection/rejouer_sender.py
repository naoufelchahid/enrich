"""Double Responses déterministe. Seuls le dossier et les réponses déjà reçues pilotent un tour."""

import json
from datetime import datetime
from pathlib import Path


def tour(entree, reponses):
    d = entree["donnees"]
    identite = {k: entree[k] for k in ("role", "parcours_id", "revision")}
    if "derniere_sortie" in d:
        return dict(d["derniere_sortie"], **identite)
    f = d["etat_durable"]

    def operation(nom):
        return {
            "operation": nom,
            "parcours_id": entree["parcours_id"],
            "revision": entree["revision"],
            "validation_id": d["validation_id"],
            "tentative_id": d["tentative_id"],
        }

    def rendre(issue, motif, preuve):
        etat = {"accepte": "ok", "refuse": "ok", "attente": "attente"}.get(
            issue, "examen"
        )
        suite = {"incertain": "rapprocher", "attente": "attendre"}.get(
            issue, "consigner"
        )
        resultat = {
            k: preuve.get(k)
            for k in (
                "date_tentative",
                "reference_fournisseur",
                "confirmation_fournisseur",
                "origine_refus",
                "code_erreur",
                "motif",
            )
        }
        resultat.update(
            issue=issue,
            tentative_id=d["tentative_id"],
            suite=suite,
            soumission_engagee=preuve.get(
                "soumission_engagee", preuve.get("engagement")
            ),
        )
        return dict(
            **identite,
            etat=etat,
            motif=None if etat == "ok" else motif,
            resultat=resultat,
        )

    if reponses:
        p = reponses[-1]
        if "erreur" in p:
            return rendre("incertain", "Engagement indéterminé", {})
        if "verdict" in p:
            if (p["revision"], p["cible_id"], p["verdict"], p["issue"]) == (
                entree["revision"],
                f["cible_id"],
                "ok",
                "verification_positive",
            ):
                return operation("soumettre")
            return rendre(
                "bloque" if p["verdict"] == "invalid" else "suspendu",
                "Contrôle standard périmé"
                if p["revision"] != entree["revision"]
                else f"Contrôle standard non valide ({p['verdict']})",
                p,
            )
        return rendre(p["issue"], "Confirmation à rapprocher", p)
    if f.get("issue"):
        return rendre(f["issue"], f.get("motif", "Suspension confirmée"), f)
    if f["engagement"]:
        return operation("rapprocher")
    if (
        f.get("version_message") != f.get("version_validee")
        or not f.get("preuve_cible", True)
        or f.get("cible_demandee", f.get("preuve_cible")) != f.get("preuve_cible")
    ):
        return rendre("suspendu", "Version ou cible non validée", f)
    if not f.get("creneau_ouvert", True) or datetime.fromisoformat(
        f.get("prochaine_reprise", f["heure"])
    ) > datetime.fromisoformat(f["heure"]):
        return rendre("attente", "Échéance ou créneau à attendre", f)
    if d["mode"] == "orientation_standard":
        if f["verification"] == "catch_all" and not f.get("examen_humain"):
            return rendre("suspendu", "catch_all", f)
        return operation("verifier_standard")
    return operation("soumettre")


def graphe():
    # Isoler le nœud natif et ses gardes. Le script final capture la sortie brute.
    g = json.loads(Path("/graphe/graph.json").read_text())
    r = json.loads(Path("/graphe/runtime.json").read_text())
    node = g["root"]
    while node["children"][0]["name"] != "sender":
        node = node["children"][-1]["otherwise"]
    g["root"] = node
    node["name"] = "run"
    g["initialInput"] = node["children"][0]["input"]
    sortie = node["children"][1]["otherwise"]["children"][0]
    sortie["input"]["fields"] = {"out_sender": g["initialInput"]["fields"]["in_sender"]}
    sortie["inputBindings"] = [
        b for b in sortie["inputBindings"] if b["target"] == ["out_sender"]
    ]
    r["nodes"] = {
        "sender": r["nodes"]["sender"],
        "sortie_sender": {
            "kind": "script",
            "command": [
                "python3",
                "-I",
                "-c",
                "import json,sys; open('/tmp/brut','x').write(json.load(sys.stdin)['out_sender']); print('null')",
            ],
        },
    }
    for name, obj in (("graph", g), ("runtime", r)):
        Path("/tmp/" + name + ".json").write_text(json.dumps(obj))


def main():
    import subprocess

    from .catalogue import charger

    graphe()
    out = Path("/out/sender")
    out.mkdir()
    ressources = [
        Path(p).read_text()
        for p in (
            "/ressources/prompts/sender.md",
            "/ressources/skills/enrich-sender/SKILL.md",
        )
    ]
    for cas in charger("/catalogue.json").values():
        if cas.role != "sender":
            continue
        sim = cas.simulation()
        entree = cas.entree()
        runs = []
        for i in range(3):
            reponses = [a["resultat"] for a in sim.appels]
            demande = {"entree": entree, "ressources": ressources, "reponses": reponses}
            Path("/tmp/input.json").write_text(
                json.dumps({"in_sender": json.dumps(demande)})
            )
            Path("/out/sender.json").write_text(json.dumps(tour(entree, reponses)))
            path = out / f"{cas.id}-{i}.ndjson"
            with path.open("x") as fichier:
                subprocess.run(
                    [
                        "zeroshot",
                        "run",
                        "--title",
                        "sender",
                        "--workspace",
                        "--cwd",
                        "/tmp/workspace",
                        "--no-environment",
                        "--graph",
                        "/tmp/graph.json",
                        "--runtime-config",
                        "/tmp/runtime.json",
                        "--input",
                        "/tmp/input.json",
                    ],
                    stdout=fichier,
                    check=True,
                    timeout=90,
                )
            fin = json.loads(path.read_text().splitlines()[-1])
            if fin["status"]["terminalResult"]["status"] != "succeeded":
                raise RuntimeError(cas.id)
            runs.append(fin["runId"])
            brut = Path("/tmp/brut")
            sortie = json.loads(brut.read_text())
            brut.unlink()
            if "operation" not in sortie:
                break
            sim.appel("depart_controle", sortie)
        else:
            raise RuntimeError("Trop de tours")
        (out / (cas.id + ".json")).write_text(
            json.dumps(
                {
                    "entree": entree,
                    "appels": sim.appels,
                    "sortie": sortie,
                    "runs": runs,
                    "version": "zeroshot-17.6.1-double-sender-v2",
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
