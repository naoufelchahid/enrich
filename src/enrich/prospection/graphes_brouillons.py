"""Adaptateurs Zeroshot du mode brouillons. Les scripts ne disposent d'aucun transport."""

import json
import logging
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from .brouillons import TAILLE_INCONNUE, segmenter
from .journal import encoder
from .outils_brouillons import CollecteInterrompue, serveur, verifier_collecte
from .ressources_brouillons import (
    ANGLES,
    CTA,
    EntreeBrouillon,
    IdentiteAVerifier,
    RevueInterrompue,
    extraire_resultat,
    instructions_brouillons,
)
from .traces_outils import noter, publier

RACINE = Path(__file__).resolve().parents[3]


def joindre_avant_persona(racine, runtime):
    """Promouvoir les deux lectures avant de lancer la synthèse du contact."""
    collecte, consolidation = racine["children"][:2]
    contact = next(b for b in collecte["branches"] if b["name"] == "contact")
    collecte["promotedStatePaths"] = [["recherche_valide"], ["identification_valide"]]
    sequence = contact
    for role in ("entree_identification", "identification", "sortie_identification"):
        if sequence["children"][0]["name"] != role:
            raise ValueError("Structure de la branche contact incompatible")
        sequence["promotedStatePaths"] = [["identification_valide"]]
        sequence = sequence["children"][1]["otherwise"]
    signal = sequence["children"][0]
    analyse = next(b for b in signal["branches"] if b["name"] == "analyse")
    # Le dernier contrôle de sortie conserve un terminus local sans invitation.
    fin = next(b for b in signal["branches"] if b["name"] == "invitation")
    fin.update(name="fin_identification", worker="fin_identification.script@1")
    runtime["nodes"]["fin_identification"] = runtime["nodes"].pop("invitation")
    sequence["children"] = [fin]
    sequence["promotedStatePaths"] = []
    entree = analyse["children"][0]
    entree["input"]["fields"]["recherche_valide"] = consolidation["input"]["fields"][
        "recherche_valide"
    ]
    entree["inputBindings"].append(
        next(
            b
            for b in consolidation["inputBindings"]
            if b["target"] == ["recherche_valide"]
        )
    )
    racine["children"].insert(1, analyse)


def configuration(nom, travail, approche=None):
    base = RACINE / "graphs" / ("prospection-" + nom)
    g, r = [json.loads((base / f"{k}.json").read_text()) for k in ("graph", "runtime")]
    if nom == "individuelle":
        instructions = instructions_brouillons(RACINE, approche)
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
        joindre_avant_persona(g["root"], r)
        g["initialInput"]["fields"]["identification_valide"] = {
            "type": {"kind": "string"},
            "required": True,
        }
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
                if "identification_valide" in n.get("state", {}).get("fields", {}):
                    n["state"]["fields"]["identification_valide"]["required"] = True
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
                "apps._default.enabled=false",
                "-c",
                serveur(k, travail),
            ]
        else:
            node["command"] = [sys.executable, "-m", __spec__.name, k, str(travail)]
    return g, r


def lancer(nom, travail, task, *, valider=False, donnees=None, approche=None):
    g, r = configuration(nom, travail, approche)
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


def segment_fiche(ligne, plan):
    if plan.approche != "segmentation":
        return plan.approche
    return (
        plan.segments.get(ligne.get("entreprise"))
        or segmenter(ligne.get("effectif"))
        or "inconnue"
    )


def segment_recherche(r):
    bas, haut = r.get("effectif_min"), r.get("effectif_max")
    if (
        bas
        and haut
        and 0 < bas <= haut
        and segmenter(bas) == segmenter(haut)
        and re.match(r"https?://[^/\s]+", r.get("source_effectif") or "")
        and r.get("faits")
    ):
        return segmenter(bas)
    return None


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
        approche = segment_fiche(ligne, plan)
        if plan.approche == "segmentation":
            fiche["effectif"] = ligne.get("effectif")
            fiche["secteur"] = ligne.get("secteur_entreprise") or fiche["secteur"]
        parcours = uuid4().hex
        (d / "plan.json").write_text(
            encoder(
                {
                    "parcours_id": parcours,
                    "options": plan.model_dump(),
                    "profil": approche,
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
                approche=approche,
                donnees={
                    "recherche_valide": entree_entreprise(fiche, parcours, maintenant)
                },
            )
        except (subprocess.SubprocessError, RuntimeError):
            if (d / "taille_inconnue.json").exists():
                return {"refus": TAILLE_INCONNUE, "runs": [pilote]}
            examen = d / "identite_a_verifier.json"
            if examen.exists():
                return {"refus": json.loads(examen.read_text()), "runs": [pilote]}
            if (d / "angle_incompatible.json").exists():
                raise RevueInterrompue(
                    "Angle incompatible avec l’approche choisie. Aucun dépôt pour ce contact."
                ) from None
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


ECONOMIE_TEMPS = re.compile(
    r"\b(?:temps (?:gagn[ée]s?|économisé|épargné|libéré)|gains? de temps"
    r"|(?:gagn\w*|économis\w*|épargn\w*) (?:du |de la |davantage de |en )?temps)\b",
    re.IGNORECASE,
)


def verifier_redaction(objet, corps, approche):
    """Contrôles de forme. Le Reviewer juge le fond selon l’approche."""
    erreurs = []
    blocs = re.split(r"\n\s*\n", corps.strip().replace("\r\n", "\n"))
    salutation = re.fullmatch(r"Bonjour(?: [^,\r\n]+)?,", blocs[0], re.IGNORECASE)
    if not salutation or len(blocs) != 5:
        erreurs.append(
            "Isolez la salutation puis écrivez quatre paragraphes séparés par une ligne "
            "vide : accroche, enjeu, accompagnement, invitation."
        )
    else:
        if approche in ("grande", "transformation") and not re.search(
            r"\bshadow\s+(?:ai|ia)\b", blocs[1], re.IGNORECASE
        ):
            erreurs.append(
                "Nommez le Shadow IA dans le premier paragraphe après la salutation, "
                "expliquez son sens et un coût plausible."
            )
        invitation = " ".join(blocs[4].casefold().split())
        if approche in ("grande", "transformation"):
            if (
                "audit sans engagement" not in invitation
                or "potentiel digital" not in invitation
                or re.search(r"\b(?:appel|15 minutes|quinze minutes)\b", invitation)
            ):
                erreurs.append(
                    "Proposez uniquement un audit sans engagement pour révéler "
                    "le potentiel digital de l’entreprise au quatrième paragraphe."
                )
        elif approche == "petite":
            if (
                not re.search(r"\b(?:15|quinze) minutes?\b", invitation)
                or "audit" in invitation
            ):
                erreurs.append("Proposez uniquement un appel de 15 minutes.")
        elif approche == "moyenne":
            if (
                "audit" not in invitation
                or "sans engagement" not in invitation
                or re.search(r"\b(?:appel|15 minutes|quinze minutes)\b", invitation)
            ):
                erreurs.append(
                    "Proposez uniquement un audit de maturité digitale sans engagement."
                )
        elif not re.search(r"\bproductivité\b", blocs[2], re.IGNORECASE):
            erreurs.append(
                "Nommez la productivité dans le deuxième paragraphe et reliez-la "
                "à la valeur créée pour les moyens engagés."
            )
    if any(ECONOMIE_TEMPS.search(" ".join(t.split())) for t in (objet, corps)):
        erreurs.append(
            "Retirez les expressions de gain de temps de l’objet et du corps. "
            "Parlez de productivité."
        )
    return erreurs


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

    def profil():
        plan = lire("plan")
        if (d / "segment.json").exists():
            return lire("segment")
        return plan.get("profil", plan.get("options", {}).get("approche"))

    if nom.startswith("entree_"):
        role = nom[7:]
        noter(d, role, "entree")
        plan = lire("plan")
        req = {"fiche": fiche, "date_reference": plan["instant"]}
        if role not in ("identification", "persona"):
            fiche.pop("linkedin", None)
        if role == "persona":
            req["identification"] = lire("identification")
            inconnu = plan.get("profil") == "inconnue"
            req["recherche"] = extraire_resultat(
                raw["recherche_valide"],
                plan["parcours_id"],
                "recherche",
                avec_effectif=inconnu,
            )
            if inconnu:
                segment = segment_recherche(req["recherche"])
                if not segment:
                    garder("taille_inconnue", True)
                    raise ValueError(TAILLE_INCONNUE)
                garder("segment", segment)
        if role in ("persona", "angle", "writer", "reviewer") and profil() in CTA:
            req["segment"] = profil()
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
        except IdentiteAVerifier as exc:
            garder("identite_a_verifier", str(exc))
            raise
        except RevueInterrompue as exc:
            garder("revue_interrompue", str(exc))
            raise
        if not isinstance(v, dict) or not v:
            raise ValueError(role)
        if role == "angle":
            approche = profil()
            if approche is not None and (
                v["angle"] not in ANGLES[approche]
                or (approche in CTA and v["cta"] != CTA[approche])
            ):
                garder("angle_incompatible", True)
                raise ValueError("Angle incompatible avec le plan")
        if role == "writer":
            v = {k: v[k].strip() for k in ("objet", "corps")}
            garder("writer", v)
            return None
        if role == "reviewer":
            w = lire("writer")
            erreurs = []
            if (
                len(w["objet"].splitlines()) != 1
                or not 3 <= len(w["objet"].split()) <= 9
            ):
                erreurs.append("Objet sur une ligne de 3 à 9 mots.")
            if not 70 <= len(w["corps"].split()) <= 100 or w["corps"].count("?") > 2:
                erreurs.append("Corps de 70 à 100 mots avec deux questions maximum.")
            contenu = (w["objet"] + " " + w["corps"]).casefold()
            operationnel = lire("decision")["angle"] not in ("transformation", "grande")
            if operationnel and re.search(r"\bshadow\s+(?:ai|ia)\b", contenu):
                erreurs.append("Retirer le Shadow IA de ce message.")
            approche = profil()
            erreurs.extend(verifier_redaction(w["objet"], w["corps"], approche))
            if erreurs:
                v = {"accepte": False, "observations": v["observations"] + erreurs}
            if not v["accepte"]:
                historique = lire("motifs") if (d / "motifs.json").exists() else []
                historique.append(
                    v["observations"] or ["Refus sans précision du relecteur."]
                )
                garder("motifs", historique)
            garder("reviewer", v)
            return None
        garder(role, v)
        return sortie(v)
    if nom == "consolider":
        dossier = {
            "identification": lire("identification"),
            "persona": lire("persona"),
            "recherche": extraire_resultat(
                raw["recherche_valide"],
                lire("plan")["parcours_id"],
                "recherche",
                avec_effectif=lire("plan").get("profil") == "inconnue",
            ),
        }
        garder("dossier", dossier)
        return sortie(dossier)
    if nom == "arbitrer":
        return sortie(fiche["id"])
    if nom == "appliquer":
        return sortie(lire("dossier"))
    if nom == "ouvrir":
        garder("decision", lire("angle"))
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
            else {
                "refus": "Examen humain · trois versions refusées",
                "examen": {**lire("writer"), "motifs": lire("motifs")},
            }
        )
        garder("validation", {**v, "angle": lire("decision")["angle"]})
        return sortie("brouillon")
    raise ValueError(nom)


if __name__ == "__main__":
    print(encoder(noeud(sys.argv[1], Path(sys.argv[2]), json.load(sys.stdin))))
