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
from .catalogue_fixe import (
    ACTIF,
    boucle_fixe,
    catalogue_fixe,
    proposer,
    valider_selection,
)
from .journal import encoder
from .linkedin_brouillons import tentatives_epuisees
from .outils_brouillons import CollecteInterrompue, serveur, verifier_collecte
from .ressources_brouillons import (
    AXES,
    LIGNES,
    PREFIXES,
    EntreeBrouillon,
    ExamenCommercial,
    IdentiteAVerifier,
    RevueInterrompue,
    bibliotheque,
    extraire_resultat,
    instructions_brouillons,
    version,
)
from .traces_outils import noter, publier

RACINE = Path(__file__).resolve().parents[3]


def joindre_decision(g, runtime):
    """Joindre les deux lectures directement à l'entrée du décideur."""
    racine = g["root"]
    collecte, consolidation, suite = racine["children"]
    contact = next(b for b in collecte["branches"] if b["name"] == "contact")
    collecte["promotedStatePaths"] = [["recherche_valide"], ["identification_valide"]]
    sequence = contact
    for role in ("entree_identification", "identification", "sortie_identification"):
        if sequence["children"][0]["name"] != role:
            raise ValueError("Structure de la branche contact incompatible")
        sequence["promotedStatePaths"] = [["identification_valide"]]
        sequence["children"][1]["promotedStatePaths"] = [["identification_valide"]]
        sequence = sequence["children"][1]["otherwise"]
    signal = sequence["children"][0]
    fin = next(b for b in signal["branches"] if b["name"] == "invitation")
    fin.update(name="fin_identification", worker="fin_identification.script@1")
    nodes = runtime["nodes"]
    nodes["fin_identification"] = nodes.pop("invitation")
    sequence["children"] = [fin]
    sequence["promotedStatePaths"] = []
    for nom in ("consolider", "arbitrer", "appliquer"):
        if suite["name"] != nom + "_check":
            raise ValueError("Structure avant décision incompatible")
        suite = suite["otherwise"]["children"]
        if nom != "appliquer":
            suite = suite[1]
    entree = suite[0]
    entree["input"] = consolidation["input"]
    entree["inputBindings"] = consolidation["inputBindings"]
    racine["children"] = [collecte, *suite]
    for nom in (
        "entree_persona",
        "persona",
        "sortie_persona",
        "fin_analyse",
        "consolider",
        "arbitrer",
        "appliquer",
    ):
        del nodes[nom]

    # Seuls les identifiants structurels du graphe de base sont renommés.
    def adapter(obj):
        if isinstance(obj, str):
            return obj.replace("persona_valide", "identification_valide").replace(
                "angle", "decision"
            )
        if isinstance(obj, list):
            return [adapter(x) for x in obj]
        if isinstance(obj, dict):
            if obj.get("kind") == "record":
                for cle in ("in_persona", "out_persona", "plan", "cible", "dossier"):
                    obj["fields"].pop(cle, None)
            if obj.get("name") == "ouvrir" and "inputBindings" in obj:
                obj["inputBindings"] = [
                    b for b in obj["inputBindings"] if b["target"] != ["dossier"]
                ]
            return {adapter(k): adapter(v) for k, v in obj.items()}
        return obj

    return adapter(g), adapter(runtime)


CONTROLES_EXAMEN = {
    "entree_decision": "collecte",
    "sortie_decision": "decision",
    "validation": "redaction",
}


def configuration(nom, travail, approche=None):
    base = RACINE / "graphs" / ("prospection-" + nom)
    g, r = [json.loads((base / f"{k}.json").read_text()) for k in ("graph", "runtime")]
    if nom == "individuelle":
        commit = version(RACINE)
        fixe = (travail / ACTIF).exists()
        instructions = instructions_brouillons(RACINE, approche, commit=commit, fixe=fixe)
        if fixe:
            catalogue = catalogue_fixe(RACINE, commit)
            ids = valider_selection(catalogue, json.loads((travail / ACTIF).read_text()))
            catalogue["mails"] = {k: catalogue["mails"][k] for k in ids}
        else:
            catalogue = bibliotheque(RACINE, commit)
        (travail / "catalogue.json").write_text(encoder(catalogue))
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
        g, r = joindre_decision(g, r)
        g["initialInput"]["fields"]["identification_valide"] = {
            "type": {"kind": "string"},
            "required": True,
        }
        for ancien in ("entree_recherche", "sortie_recherche", "fin_entreprise"):
            del r["nodes"][ancien]
        r["nodes"]["recherche"] = json.loads(
            (base / "brouillons/recherche.json").read_text()
        )

        for role in ("recherche", "identification", "decision", "writer", "reviewer"):
            r["nodes"][role].update(
                model="gpt-6.3-astra"
                if role in ("decision", "reviewer")
                else "gpt-6.2-sol",
                effort="low" if role in ("recherche", "identification") else "medium",
            )

        # Terminer après la revue. Aucun nœud Sender dans le graphe déployé.
        def adapter(n):
            if isinstance(n, list):
                for v in n:
                    adapter(v)
            if isinstance(n, dict):
                if "identification_valide" in n.get("state", {}).get("fields", {}):
                    n["state"]["fields"]["identification_valide"]["required"] = True
                nom_noeud = n.get("name", "")
                if n.get("kind") == "step" and nom_noeud in CONTROLES_EXAMEN:
                    n.update(
                        kind="verifier",
                        signals={"decision": ["continuer", "examen"]},
                        diagnostic={"kind": "null"},
                    )
                controle = nom_noeud.removesuffix("_check")
                if n.get("kind") == "choice" and controle in CONTROLES_EXAMEN:
                    # La branche d'erreur technique existante reste prioritaire.
                    n["branches"].append({
                        "when": {
                            "kind": "in",
                            "value": {"name": controle, "source": "signal", "field": "decision"},
                            "labels": ["examen"],
                        },
                        "node": {
                            "kind": "succeed",
                            "name": "examen_humain_" + CONTROLES_EXAMEN[controle],
                            "output": {"kind": "null"},
                            "bindings": [],
                        },
                    })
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

        if fixe:
            boucle_fixe(g, r)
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
                    k: (fiche.get(k) or "")[:450]
                    if k == "description"
                    else fiche.get(k)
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
            fiche["nom_complet"] = bool(
                all(
                    (ligne.get("identite") or {}).get(k)
                    for k in ("firstName", "lastName")
                )
            )
            fiche["axe_impose"] = AXES.get(plan.segments.get(ligne.get("entreprise")))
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
        selection = settings.data_dir / ACTIF
        if selection.exists():
            (d / ACTIF).write_bytes(selection.read_bytes())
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
        validation = json.loads((d / "validation.json").read_text())
        if validation.get("refus"):
            return {**validation, "runs": [pilote, individuel]}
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


def salutation(d, fiche, identification):
    """N'accepter une civilité que si elle figure avec le nom dans la lecture LinkedIn."""
    nom = " ".join((fiche.get("nom") or "").split())
    if not nom or not fiche.get("nom_complet") or any(c in nom for c in ",<>@"):
        return "Bonjour,"
    titre = identification.get("civilite")
    preuve = " ".join((identification.get("preuve_civilite") or "").split()).casefold()
    profil = d / "get_person_profile.json"
    if titre and preuve and profil.exists():
        lecture = json.loads(profil.read_text())["resultat"]
        contenu = " ".join(lecture.get("contenu", "").split()).casefold()
        if (
            lecture.get("etat") == "ok"
            and preuve in contenu
            and re.search(
                r"\b" + re.escape(f"{titre} {nom}".casefold()) + r"\b", preuve
            )
        ):
            return f"Bonjour {titre} {nom},"
    return f"Bonjour {nom},"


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

    fixe = (d / ACTIF).exists()

    def refuser(motif):
        garder("validation", {"refus": motif})
        if nom in CONTROLES_EXAMEN or nom == "sortie_identification":
            return sortie("examen")
        return None

    if nom.startswith("entree_"):
        role = nom[7:]
        noter(d, role, "entree")
        plan = lire("plan")
        if role == "identification":
            req = {
                "fiche": {
                    k: fiche.get(k) for k in ("nom", "linkedin", "societe", "poste")
                },
                "date": plan["instant"],
            }
        elif role == "decision":
            inconnu = plan.get("profil") == "inconnue"
            try:
                recherche = extraire_resultat(
                    raw["recherche_valide"],
                    plan["parcours_id"],
                    "recherche",
                    avec_effectif=inconnu,
                )
            except ExamenCommercial as exc:
                return refuser(str(exc))
            except RevueInterrompue as exc:
                garder("revue_interrompue", str(exc))
                raise
            if (d / "validation.json").exists():
                return sortie("examen")
            taille = (
                segment_recherche(recherche)
                if inconnu
                else segmenter(fiche.get("effectif"))
            )
            if inconnu and not taille:
                return refuser(TAILLE_INCONNUE)
            identite = lire("identification")
            faits = [x.strip()[:320] for x in recherche["faits"] if x.strip()][:3]
            impose = fiche.get("axe_impose")
            req = {
                "societe": fiche.get("societe"),
                "fonction": identite.get("fonction") or fiche.get("poste"),
                "secteur": fiche.get("secteur"),
                "taille": taille,
                "axe_impose": impose,
                "faits": faits,
            }
            catalogue = lire("catalogue")
            if fixe:
                essais = lire("essais") if (d / "essais.json").exists() else []
                options = proposer(catalogue, fiche.get("secteur"), impose, essais)
                if not options:
                    return refuser("Examen humain · Aucune combinaison approuvée disponible.")
                garder("options", list(options))
                codes = sorted({k.split("-")[1] for k in options})
                req["modeles"] = {k: catalogue["modeles"][k]["titre"] for k in codes}
                req["secteurs"] = {
                    k: v["nom"] for k, v in catalogue["secteurs"].items()
                    if any(c.startswith(k + "-") for c in options)
                }
                req["combinaisons"] = list(options)
                if essais:
                    req["refus"] = lire("motifs")[-1]
            else:
                req["patterns"] = {
                    code: p["signal"]
                    for code, p in catalogue.items()
                    if not impose or code.startswith(PREFIXES[impose])
                }
        else:
            choix = lire("decision")
            req = {
                k: choix[k]
                for k in ("axe", "pattern", "secteur", "ligne_directrice", "intention")
            }
            if role == "writer":
                ref = lire("catalogue")[choix["pattern"]]
                req["modele"] = {k: ref[k] for k in ("objet", "p1", "p3", "p4")}
                if (d / "reviewer.json").exists():
                    req["version_precedente"] = lire("modifications")
                    req["corrections"] = lire("reviewer")["observations"]
            else:
                req["texte"] = lire("writer")
        return sortie(
            EntreeBrouillon(
                parcours_id=plan["parcours_id"], revision=1, role=role, donnees=req
            ).model_dump()
        )
    if fixe and nom == "writer":
        choix = lire("decision")
        catalogue = lire("catalogue")
        modele = catalogue["modeles"][choix["pattern"]]
        p2 = catalogue["mails"][choix["combinaison"]]
        corps = "\n\n".join([
            salutation(d, fiche, lire("identification")),
            modele["p1"], p2, modele["p3"], modele["p4"],
        ])
        garder("modifications", {"objet": modele["objet"], "paragraphe_2": p2})
        garder("writer", {"objet": modele["objet"], "corps": corps})
        return None
    if nom.startswith("sortie_"):
        role = nom[7:]
        noter(d, role, "sortie")
        try:
            v = extraire_resultat(
                raw["out_" + role],
                lire("plan")["parcours_id"],
                role,
                fixe=fixe,
                lecture_epuisee=role == "identification" and tentatives_epuisees(d),
            )
            verifier_collecte(d, role)
        except CollecteInterrompue:
            garder("collecte_interrompue", role)
            raise
        except (IdentiteAVerifier, ExamenCommercial) as exc:
            return refuser(str(exc))
        except RevueInterrompue as exc:
            garder("revue_interrompue", str(exc))
            raise
        except ValueError as exc:
            garder(
                "revue_interrompue",
                f"Réponse de {role} invalide. Vérifiez le contrat du rôle.",
            )
            raise RevueInterrompue("Réponse invalide") from exc
        if role == "decision" and fixe:
            cle = v["combinaison"]
            if cle not in lire("options"):
                return refuser("Examen humain · Combinaison non autorisée.")
            sec, code, variante = cle.split("-")
            axe = next(k for k, prefixe in PREFIXES.items() if prefixe == code[0])
            catalogue = lire("catalogue")
            v.update(
                pattern=code, axe=axe, secteur=sec,
                ligne_directrice=variante,
                intention=catalogue["variantes"][code[0]]["ABC".index(variante)],
                angle=next(k for k, a in AXES.items() if a == axe),
            )
            essais = lire("essais") if (d / "essais.json").exists() else []
            garder("essais", [*essais, cle])
        elif role == "decision":
            if (
                not v["pattern"].startswith(PREFIXES[v["axe"]])
                or fiche.get("axe_impose") not in (None, v["axe"])
                or not v["ligne_directrice"].startswith(LIGNES[v["axe"]])
                or not v["intention"].strip()
                or re.search(r"https?://|www\.", v["secteur"] + " " + v["intention"], re.IGNORECASE)
            ):
                return refuser(
                    "Examen humain · Axe, modèle ou intention sectorielle incompatible."
                )
            v["angle"] = next(k for k, a in AXES.items() if a == v["axe"])
        if role == "writer":
            ref = lire("catalogue")[lire("decision")["pattern"]]
            modifications = {k: v[k].strip() for k in ("objet", "paragraphe_2")}
            garder("modifications", modifications)
            corps = "\n\n".join(
                [
                    salutation(d, fiche, lire("identification")),
                    ref["p1"],
                    modifications["paragraphe_2"],
                    ref["p3"],
                    ref["p4"],
                ]
            )
            garder("writer", {"objet": modifications["objet"], "corps": corps})
            return None
        if role == "reviewer":
            w = lire("writer")
            erreurs = []
            p2 = lire("modifications")["paragraphe_2"]
            if (
                len(p2.splitlines()) != 1
                or not 15 <= len(p2.split()) <= 22
                or "?" in p2
            ):
                erreurs.append(
                    "Limitez le deuxième paragraphe à 15–22 mots sur une ligne sans question."
                )
            if (
                len(w["objet"].splitlines()) != 1
                or not 3 <= len(w["objet"].split()) <= 8
                or re.match(r"^(?:re|tr|fw|fwd)\s*:", w["objet"], re.IGNORECASE)
            ):
                erreurs.append(
                    "Objet fidèle de 3 à 8 mots sur une ligne, sans faux préfixe."
                )
            if not 70 <= len(w["corps"].split()) <= 100 or w["corps"].count("?") > 2:
                erreurs.append("Corps de 70 à 100 mots avec deux questions maximum.")
            approche = lire("decision")["angle"]
            if approche != "grande" and re.search(
                r"\bshadow\s+(?:ai|ia)\b", w["objet"] + " " + p2, re.IGNORECASE
            ):
                erreurs.append(
                    "Retirez le Shadow IA de l’objet et du deuxième paragraphe."
                )
            erreurs.extend(verifier_redaction(w["objet"], w["corps"], approche))
            if erreurs or v["observations"]:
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
    if nom == "ouvrir":
        garder("tour", 0)
        return None
    if nom == "auteur":
        return signal("writer" if lire("tour") % 2 == 0 else "reviewer")
    if nom == "correction":
        if (d / "validation.json").exists():
            return signal("fin")
        if fixe:
            fin = lire("reviewer")["accepte"] or len(lire("essais")) >= 3
            return signal("fin" if fin else "continuer")
        n = lire("tour") + 1
        garder("tour", n)
        if n % 2 == 0 and (lire("reviewer")["accepte"] or n >= 6):
            return signal("fin")
        return signal("continuer")
    if nom == "validation":
        if (d / "validation.json").exists():
            return sortie("examen")
        v = (
            lire("writer")
            if lire("reviewer")["accepte"]
            else {
                "refus": "Examen humain · trois versions refusées",
                "examen": {**lire("writer"), "motifs": lire("motifs")},
            }
        )
        choix = lire("decision")
        garder(
            "validation",
            {
                **v,
                **choix,
            },
        )
        return sortie("brouillon")
    raise ValueError(nom)


def executer_noeud(nom, dossier, raw):
    resultat = noeud(nom, dossier, raw)
    if nom not in CONTROLES_EXAMEN:
        return resultat
    fichier = dossier / "validation.json"
    examen = fichier.exists() and json.loads(fichier.read_text()).get("refus")
    return {
        "output": resultat,
        "signals": {"decision": "examen" if examen else "continuer"},
        "diagnostic": None,
    }


if __name__ == "__main__":
    print(encoder(executer_noeud(sys.argv[1], Path(sys.argv[2]), json.load(sys.stdin))))
