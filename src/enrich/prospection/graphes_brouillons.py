"""Adaptateurs Zeroshot du mode brouillons. Les scripts ne disposent d'aucun transport."""

import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from .classement import ANGLES, classer_angles
from .journal import encoder
from .outils_brouillons import CollecteInterrompue, serveur, verifier_collecte
from .ressources_brouillons import (
    EntreeBrouillon,
    RevueInterrompue,
    extraire_resultat,
    instructions_brouillons,
)
from .traces_outils import noter, publier

RACINE = Path(__file__).resolve().parents[3]


def configuration(nom, travail):
    base = RACINE / "graphs" / ("prospection-" + nom)
    g, r = [json.loads((base / f"{k}.json").read_text()) for k in ("graph", "runtime")]
    if nom == "individuelle":
        instructions = instructions_brouillons(RACINE)
        charges = set()
        # Relier le worker natif directement au point de jonction des branches.
        branche = next(
            b for b in g["root"]["children"][0]["branches"] if b["name"] == "entreprise"
        )
        etape = branche["children"][1]["otherwise"]["children"][0]
        if etape["name"] != "recherche":
            raise ValueError("Branche entreprise incompatible")
        etape["inputBindings"][0]["value"]["path"] = ["recherche_valide"]
        etape["writeBindings"][0]["target"] = ["recherche_valide"]
        branche["children"] = [etape]
        for ancien in ("entree_recherche", "sortie_recherche", "fin_entreprise"):
            del r["nodes"][ancien]
        r["nodes"]["recherche"] = json.loads(
            (base / "brouillons/recherche.json").read_text()
        )

        # Terminer après la revue. Aucun nœud Sender dans le graphe déployé.
        def adapter(n):
            if isinstance(n, list):
                for v in n:
                    adapter(v)
            if isinstance(n, dict):
                if n.get("name") == "after_validation":
                    n["children"] = [
                        {
                            "kind": "succeed",
                            "name": "brouillon_valide",
                            "output": {"kind": "null"},
                            "bindings": [],
                        }
                    ]
                    return
                if n.get("worker", "").endswith(".agent@1"):
                    role = n["name"]
                    charges.add(role)
                    n["instructions"] = f"ROLE_{role}\n{instructions[role]}"
                for v in n.values():
                    adapter(v)

        adapter(g["root"])
        if charges != instructions.keys():
            raise ValueError("Rôles incomplets dans le graphe brouillons")
    for k, node in list(r["nodes"].items()):
        if "sender" in k or k == "depart_controle":
            del r["nodes"][k]
        elif k == "recherche":
            continue
        elif node["kind"] == "agent":
            node["harnessConfig"]["args"] = [
                "-c",
                'sandbox_mode="read-only"',
                "-c",
                serveur(k, travail),
            ]
        else:
            node["command"] = [sys.executable, "-m", __spec__.name, k, str(travail)]
    return g, r


def lancer(nom, travail, task, *, valider=False, donnees=None):
    g, r = configuration(nom, travail)
    ident = uuid4().hex
    args = [
        "zeroshot",
        "run",
        "--workspace",
        "--cwd",
        str(travail),
        "--title",
        nom + "-" + ident,
        "--no-environment",
    ]
    entree = {k: task if k == "task" else "" for k in g["initialInput"]["fields"]}
    if donnees:
        entree.update(donnees)
    for cle, contenu in [
        ("graph", g),
        ("runtime-config", r),
        ("input", entree),
    ]:
        p = travail / (ident + cle + ".json")
        p.write_text(encoder(contenu))
        args.extend(["--" + cle, str(p)])
    if valider:
        args.append("--validate-only")
    env = {
        k: os.environ[k]
        for k in ("PATH", "HOME", "LANG", "USER", "XDG_RUNTIME_DIR", "CODEX_HOME")
        if k in os.environ
    }
    res = subprocess.run(
        args,
        env=env,
        cwd=travail,
        capture_output=True,
        text=True,
        timeout=1800,
        check=True,
    )
    if not valider:
        fin = json.loads(res.stdout.splitlines()[-1])
        if fin["status"]["terminalResult"]["status"] != "succeeded":
            raise RuntimeError(nom)
        return fin["runId"]


def entree_entreprise(fiche, parcours, maintenant):
    """Transport du contexte entreprise uniquement, sans coordonnées du contact."""
    return encoder(
        {
            "parcours_id": parcours,
            "revision": 1,
            "role": "recherche",
            "donnees": {
                "date_reference": maintenant.isoformat(),
                "fiche": {
                    k: fiche.get(k)
                    for k in ("societe", "site", "secteur", "description")
                },
            },
        }
    )


def preparer(settings, ligne, plan, maintenant):
    with TemporaryDirectory(dir=settings.data_dir) as tmp:
        d = Path(tmp)
        fiche = {
            k: ligne.get(k)
            for k in (
                "id",
                "origine",
                "nom",
                "societe",
                "site",
                "linkedin",
                "poste",
                "secteur",
                "description",
            )
        }
        parcours = uuid4().hex
        (d / "plan.json").write_text(
            encoder(
                {
                    "parcours_id": parcours,
                    "options": plan.model_dump(),
                    "instant": maintenant.isoformat(),
                    "fiche": fiche,
                }
            )
        )
        pilote = lancer("pilotage", d, "debut")
        if json.loads((d / "prise.json").read_text()) != fiche:
            raise RuntimeError("Passage incomplet")
        try:
            individuel = lancer(
                "individuelle",
                d,
                fiche["id"],
                donnees={
                    "recherche_valide": entree_entreprise(fiche, parcours, maintenant)
                },
            )
        except (subprocess.SubprocessError, RuntimeError):
            incident = d / "revue_interrompue.json"
            if incident.exists():
                raise RevueInterrompue(json.loads(incident.read_text())) from None
            if (d / "collecte_interrompue.json").exists():
                verifier_collecte(
                    d, json.loads((d / "collecte_interrompue.json").read_text())
                )
            raise
        finally:
            try:
                publier(d, parcours, fiche)
            except OSError:
                logging.getLogger(__name__).warning(
                    "Trace Tool Correctness indisponible pour %s", parcours
                )
        retour = lancer("pilotage", d, "retour")
        resultat = json.loads((d / "termine.json").read_text())
        return {**resultat, "runs": [pilote, individuel, retour]}


def noeud(nom, d, raw):
    def lire(k):
        return json.loads((d / (k + ".json")).read_text())

    def garder(k, v):
        (d / (k + ".json")).write_text(encoder(v))

    def signal(v):
        return {"output": None, "signals": {"decision": v}, "diagnostic": None}

    def sortie(v):
        return {"valeur": encoder(v)}

    if nom == "lire_journal":
        return signal(raw["task"])
    if nom in ("lire_plan", "choisir", "reserver", "transmettre"):
        from datetime import datetime

        from .brouillons import Options
        from .plan import creneau

        p = lire("plan")
        o = Options.model_validate(p["options"])
        f = p["fiche"]
        if (
            not creneau(o.plan(), datetime.fromisoformat(p["instant"]))
            or o.choix[0] != f["id"]
            or f["origine"] not in o.campagnes
        ):
            raise ValueError("Sélection périmée")
        if nom == "choisir":
            garder("choix", f)
        if nom == "reserver":
            garder("reserve", lire("choix"))
        if nom == "transmettre":
            garder("prise", lire("reserve"))
        return None
    if nom in ("synchroniser", "confirmer", "liberer"):
        if nom == "synchroniser":
            garder("retour", lire("validation"))
        elif nom == "confirmer":
            garder("confirmation", lire("retour"))
        else:
            garder("termine", lire("confirmation"))
        return None
    if nom == "invitation" or nom.startswith("fin_"):
        return None
    fiche = lire("prise")
    if raw.get("task") != fiche["id"]:
        raise ValueError("Identité")
    if nom.startswith("entree_"):
        role = nom[7:]
        noter(d, role, "entree")
        plan = lire("plan")
        req = {"fiche": fiche, "date_reference": plan["instant"]}
        if role not in ("identification", "persona"):
            fiche.pop("linkedin", None)
        if role == "persona":
            req["fonction"] = lire("identification")
        if role in ("angle", "writer", "reviewer"):
            req["dossier"] = lire("dossier")
        if role in ("writer", "reviewer"):
            req["decision"] = lire("decision")
        if role == "reviewer" or (role == "writer" and (d / "writer.json").exists()):
            req["texte"] = lire("writer")
        if role == "writer" and (d / "reviewer.json").exists():
            req["corrections"] = lire("reviewer")
        if role in ("writer", "reviewer"):
            req["version"] = lire("tour") // 2 + 1
        return sortie(
            EntreeBrouillon(
                parcours_id=plan["parcours_id"], revision=1, role=role, donnees=req
            ).model_dump()
        )
    if nom.startswith("sortie_"):
        role = nom[7:]
        noter(d, role, "sortie")
        try:
            verifier_collecte(d, role)
        except CollecteInterrompue:
            garder("collecte_interrompue", role)
            raise
        try:
            v = extraire_resultat(raw["out_" + role], lire("plan")["parcours_id"], role)
        except RevueInterrompue as exc:
            garder("revue_interrompue", str(exc))
            raise
        if not isinstance(v, dict) or not v:
            raise ValueError(role)
        if role == "angle":
            c = v["candidats"]
            if sorted(x["angle"] for x in c) != sorted(ANGLES):
                raise ValueError(role)
            v = classer_angles(c, parcours_id=fiche["id"])
            if not (d / "classement.json").exists() or lire("classement") != v:
                raise ValueError("Classement absent ou incohérent")
            if not v["gagnant"]:
                raise ValueError("Aucun angle pertinent")
        if role == "writer":
            v = {k: v[k].strip() for k in ("objet", "corps")}
            garder("writer", v)
            return None
        if role == "reviewer":
            w = lire("writer")
            if type(v["accepte"]) != bool or not isinstance(v["observations"], list):
                raise ValueError(role)
            if (
                not w["objet"]
                or len(w["objet"].splitlines()) != 1
                or len(w["corps"].split()) > 120
                or w["corps"].count("?") != 1
                or not w["corps"].endswith("?")
            ):
                v = {
                    "accepte": False,
                    "observations": [
                        "Objet sur une ligne, corps de 120 mots maximum et une seule question finale."
                    ],
                }
            garder("reviewer", v)
            return None
        garder(role, v)
        return sortie(v)
    if nom == "consolider":
        dossier = {
            "persona": lire("persona"),
            "recherche": extraire_resultat(
                raw["recherche_valide"], lire("plan")["parcours_id"], "recherche"
            ),
        }
        garder("dossier", dossier)
        return sortie(dossier)
    if nom == "arbitrer":
        return sortie(fiche["id"])
    if nom == "appliquer":
        return sortie(lire("dossier"))
    if nom == "ouvrir":
        garder("decision", lire("angle")["gagnant"])
        garder("tour", 0)
        return None
    if nom == "auteur":
        return signal("writer" if lire("tour") % 2 == 0 else "reviewer")
    if nom == "correction":
        n = lire("tour") + 1
        garder("tour", n)
        if n % 2 == 0 and (lire("reviewer")["accepte"] or n >= 6):
            return signal("fin")
        return signal("continuer")
    if nom == "validation":
        v = (
            lire("writer")
            if lire("reviewer")["accepte"]
            else {"refus": "Trois versions refusées"}
        )
        garder("validation", {**v, "angle": lire("decision")["angle"]})
        return sortie("brouillon")
    raise ValueError(nom)


if __name__ == "__main__":
    print(encoder(noeud(sys.argv[1], Path(sys.argv[2]), json.load(sys.stdin))))
