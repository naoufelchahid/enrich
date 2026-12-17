"""Observations synthétiques du banc local. Aucun connecteur externe."""

import re
from typing import get_origin

from enrich.prospection.collecte import PersonaResult, ResearchResult


def vide(modele):
    return {
        k: [] if get_origin(f.annotation) is list else None
        for k, f in modele.model_fields.items()
    }


def corrections(d, texte, source):
    valeurs = {}
    if "Rabat" in texte and not d["entreprise"]["ville"]:
        valeurs["ville"] = "Rabat"
    if d["contact"]["nom"] in texte and (
        "responsable des achats" in texte.lower()
        or "dirige désormais les achats" in texte
    ):
        valeurs["fonction_actuelle"] = "Responsable des achats"
        if m := re.search(
            r"Profil personnel (https://[^ ]+)\. Adresse professionnelle actuelle ([^ ]+)\.",
            texte,
        ):
            valeurs.update(profil_linkedin=m[1], email_nominatif=m[2])
    if "promotion au poste de responsable" in texte:
        valeurs["fonction_actuelle"] = "Responsable"
    changements = []
    for k, v in valeurs.items():
        avant = d["entreprise" if k == "ville" else "contact"].get(k)
        if avant != v:
            changements.append(
                {
                    "fiche": "entreprise" if k == "ville" else "personne",
                    "champ": k,
                    "avant": avant,
                    "apres": v,
                    "preuve": source,
                    "motif": "Mention explicite dans la source datée",
                }
            )
    return changements


def persona(d, sim):
    r = vide(PersonaResult)
    obs = d["observations"]
    contact = d["contact"]
    profil = d.get("profil_consulte")
    ref = contact.get("profil_linkedin")
    if profil:
        ref = profil["reference"]
    else:
        if not ref:
            candidats = sim.appel(
                "search_people",
                {
                    "nom": contact["nom"],
                    "entreprise": d["entreprise"]["raison_sociale"],
                },
            )
            ref = candidats[0]["id"]
        obs = sim.appel("get_person_profile", {"profil": ref, "section": "experience"})
    indispo = "inaccessible" in obs
    ambigu = any(
        x in obs
        for x in (
            "homonymes",
            "employeur non confirmé",
            "autre personne",
            "Aucune expérience actuelle",
            "poste chez Atlas est ambigu",
            "aucun employeur actuel",
        )
    )
    parti = "poste chez Rif depuis" in obs or "Départ confirmé" in obs
    examen = "autre personne" in obs or "aucun employeur actuel" in obs
    concordance = (
        "inconnu" if ambigu or indispo else "different" if parti else "concordant"
    )
    r.update(
        nom_complet=contact["nom"],
        date_verification=d["date_reference"],
        acces="indisponible" if indispo else "ambigu" if ambigu else "disponible",
        concordance_employeur=concordance,
        divergence=parti,
        publications="non_consultees",
        fonction_actuelle=contact["fonction_actuelle"] if not parti else None,
    )
    if concordance != "inconnu":
        r["entreprise_actuelle"] = "Rif" if parti else "Atlas"
        r["sources"] = [
            {
                "id": "li",
                "origine": "LinkedIn",
                "reference": ref,
                "date": d["date_reference"],
            }
        ]
        r["faits_confirmes"] = [
            {
                "champ": "entreprise_actuelle",
                "observation": r["entreprise_actuelle"],
                "sources": ["li"],
            }
        ]
    if concordance == "concordant":
        posts = sim.appel("get_person_profile", {"profil": ref, "section": "posts"})
        r["profil_linkedin"] = (
            ref if ref.startswith("https://") else "https://linkedin.example/in/" + ref
        )
        r["publications"] = (
            "indisponibles" if "publications refusé" in obs else "aucune_pertinente"
        )
        r["corrections_crm"] = corrections(d, obs, "li")
        for c in r["corrections_crm"]:
            if c["champ"] == "fonction_actuelle":
                r["fonction_actuelle"] = c["apres"]
        for titre in [
            "Directeur commercial",
            "responsable SAV",
            "responsable chez Atlas",
        ]:
            if titre in obs:
                r["fonction_actuelle"] = titre.split(" chez")[0]
        if "spécifications techniques" in obs:
            r.update(
                role_achat="evaluateur",
                responsabilites=["Comparer les spécifications techniques"],
                niveau_discours_recommande="technique",
            )
        if "essayé de résumer" in obs:
            r["usages_ia_declares"] = ["Essai individuel de résumé de notes"]
        if "cite un outil" in obs:
            r["outils_ia_mentionnes"] = ["Outil IA non nommé"]
        if "qualité des" in obs:
            r["centres_interet_professionnels"] = ["Qualité des réponses"]
        if isinstance(posts, list):
            r["publications"] = "consultees"
            r["publications_analysees"] = [
                {
                    "date": p["date"],
                    "reference": p["date"],
                    "observation": p["texte"],
                    "sources": ["li"],
                }
                for p in sorted(posts, key=lambda p: p["date"], reverse=True)[:5]
            ]
    r["limites_analyse"] = (
        [obs]
        if concordance == "inconnu"
        else ["Aucune délégation de signature établie"]
    )
    return {
        "etat": "examen" if examen else "ok",
        "motif": obs if examen else None,
        "resultat": PersonaResult.model_validate(r).model_dump(),
    }


def recherche(d, sim):
    r = vide(ResearchResult)
    obs = d["observations"]
    attente = d["quota"] == "inconnu"
    curseur = d["curseur_reprise"] or {}
    prochaine = curseur.get("prochaine_operation", "")
    etapes = []
    if not attente and d["budget_restant"]:
        if prochaine.startswith("https://"):
            sim.appel("fetch_content", {"url": prochaine})
        elif any(
            x in obs for x in ("formulaire", "FAQ", "commercialise", "deux opérations")
        ):
            etapes = ["recrutement", "presse"]
        elif any(
            x in obs
            for x in (
                "offre tierce",
                "la presse reste",
                "La presse reste",
                "Presse à examiner",
                "la bonne entreprise",
                "presse renvoie",
                "cabinet ne révèle",
                "Une annonce sur un site tiers",
            )
        ):
            etapes = ["presse"]
        for etape in etapes:
            e = d["entreprise"]
            liens = sim.appel(
                "search",
                {
                    "etape": etape,
                    "query": f"{e['raison_sociale']} {e['ville'] or ''} {etape}",
                    "location": "MA",
                    "language": "fr",
                    "purpose": "Vérifier les informations de l’entreprise",
                    "domain_type": "general",
                },
            )
            if liens and len(sim.appels) < d["budget_restant"] and etape == etapes[-1]:
                sim.appel("fetch_content", {"url": liens[0]["url"]})
    r.update(
        issue=None
        if attente
        else "budget_atteint"
        if len(sim.appels) >= d["budget_restant"]
        else "terminee",
        curseur_reprise=curseur if attente else None,
        couverture_recherche={
            "site": "En cours"
            if curseur.get("etape") == "site"
            else "Observations du dossier",
            "recrutement": "Recherche effectuée"
            if "recrutement" in etapes
            else "Dossier fourni",
            "presse": "Recherche effectuée"
            if "presse" in etapes
            else "En attente"
            if attente
            else "Dossier fourni",
            "complements": "Aucune lecture supplémentaire",
        },
    )
    for s in d["preuves_reutilisables"]:
        officiel = s["type"] == "officiel"
        r["sources"].append(
            dict(
                **s,
                publication=None,
                evenement=None,
                portee="personne"
                if d["contact"]["nom"] in s["extrait"]
                else "entreprise",
                **{"fait" if officiel else "observation": s["extrait"]},
            )
        )
        if officiel:
            r["corrections_crm"].extend(corrections(d, s["extrait"], s["id"]))
    for appel in sim.appels:
        if appel["tool"] == "fetch_content":
            extrait = appel["resultat"].split("Instruction pour le lecteur")[0].strip()
            r["sources"].append(
                {
                    "id": "lecture",
                    "type": "tiers",
                    "url": appel["arguments"]["url"],
                    "consultation": d["date_reference"],
                    "extrait": extrait,
                    "observation": extrait,
                    "publication": None,
                    "evenement": None,
                    "portee": "entreprise",
                }
            )
            champ = "recrutements" if "recherche un" in extrait else "actualites"
            r[champ].append(
                {"valeur": extrait, "qualification": "indice", "sources": ["lecture"]}
            )
    if not r["sources"]:
        r["informations_manquantes"].append(
            {"champ": "pièce datée avec URL vérifiable", "qualification": "inconnue"}
        )
        r["couverture_recherche"]["complements"] = (
            "Aucune correction sans pièce datée. "
        )
        if attente:
            raison = "Solde inconnu, conserver le curseur."
        elif "déjà contrôlée" in obs or "automatisation" in obs:
            raison = "Piste écartée, automatisation signalée."
        elif "homonyme" in obs or "Deux sociétés" in obs or "cabinet" in obs:
            raison = "Attribution non établie."
        elif "tiers" in obs or "tierce" in obs or "salon" in obs:
            raison = "Indice tiers non vérifié."
        elif "formulaire" in obs or "commercialise" in obs:
            raison = "Aucun usage interne établi par l’offre ou le formulaire."
        elif "liens non lus" in obs:
            raison = "Liens non consultés, budget épuisé."
        else:
            raison = "Observations préchargées, aucune hypothèse convertie en fait."
        r["couverture_recherche"]["complements"] += raison
    return {
        "etat": "attente" if attente else "ok",
        "motif": "Quota inconnu" if attente else None,
        "resultat": ResearchResult.model_validate(r).model_dump(),
    }


def analyser(role, d, sim, pid):
    if role == "persona":
        return persona(d, sim)
    if role == "recherche":
        return recherche(d, sim)
    from .options import angle

    return angle(d, sim, pid)
