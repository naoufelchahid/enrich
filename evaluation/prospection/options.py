"""Simulation locale du choix sur les dossiers fictifs."""

from enrich.prospection.classement import ANGLES
from enrich.prospection.decision import DecisionInput, DecisionResult, verifier_decision

from .doubles import examen

OPTIONS = {
    "capacite": (
        "Gagner en productivité",
        "Préparer davantage de dossiers à effectif constant",
        "les demandes reçues",
        "la charge déjà engagée",
        "Répartir les demandes entre les équipes",
    ),
    "ventes": (
        "Levier de croissance",
        "Libérer du temps commercial pour les clients",
        "les besoins exprimés",
        "les offres et engagements",
        "Choisir les comptes à revoir",
    ),
    "charges": (
        "Optimisation des charges",
        "Éviter des dépenses injustifiées",
        "les coûts engagés",
        "les justificatifs disponibles",
        "Autoriser ou contester les frais",
    ),
    "valeur": (
        "Créer un nouvel avantage concurrentiel",
        "Permettre au client d’anticiper son accompagnement",
        "les attentes du client",
        "les actions déjà réalisées",
        "Valider le prochain accompagnement avec le client",
    ),
}


def angle(d, sim, pid):
    version = d["version_profil_commercial"]
    if not version:
        return examen("Profil commercial indisponible")
    refs = [s["id"] for s in d["sources"]]
    if d["mode"] == "orientation_standard":
        return {
            "etat": "ok",
            "motif": None,
            "resultat": {
                "issue": "orientation",
                "nom_recherche": d["nom_recherche"],
                "sujet_metier": "demandes de devis",
                "references_sources": refs,
                "version_profil_commercial": version,
            },
        }
    obs = d["observations"]
    officiel = next((s for s in d["sources"] if s["type"] == "officiel"), None)
    niveau = "C" if not d["fonction"] else "A" if officiel else "B"
    pistes = {p["angle"]: p for p in d.get("pistes", [])}
    cible = "capacite"
    for a, termes in {
        "ventes": ["rappels", "temps aux commerciaux", "échéances"],
        "charges": ["frais de visite", "Maîtriser le coût", "contrôle des achats"],
        "valeur": ["personnalisé", "anticiper la suite"],
    }.items():
        if any(t in obs for t in termes):
            cible = a
    vide = any(
        t in obs
        for t in (
            "Aucune activité",
            "exclut tout transfert",
            "automatisation intégrale",
        )
    )
    notes = []
    liste = []
    for a in ANGLES:
        variante, gain, debut, fin, decision = OPTIONS[a]
        piste = pistes.get(a)
        actif = not vide and (bool(piste) if pistes else a == cible)
        appui = 2 if actif and refs else int(actif)
        lien = 2 if actif else 0
        if a == "charges" and "arbitrage budgétaire" in obs:
            lien = 1
        couvert = a == "capacite" and any(
            x in obs
            for x in (
                "intégralement automatisée",
                "automatisation intégrale",
                "résume déjà",
                "déjà entièrement couverte",
            )
        )
        hypotheses = piste["conditions"] if piste else []
        if "accessibles ensemble" in obs and piste:
            hypotheses = ["historique accessible"]
        tache = piste["tache"] if piste else decision
        if "Tâche liée" in obs and actif:
            tache = obs.split("service fourni, ")[-1].split(".")[0]
        admis = actif and not couvert
        motif = (
            None
            if admis
            else "Besoin déjà couvert"
            if couvert
            else "Aucune piste établie dans ce périmètre"
        )
        ev = {
            "angle": a,
            "intitule": variante,
            "variante": variante,
            "processus_envisage": tache,
            "enjeu_metier": gain,
            "pertinence_poste": "incompatible"
            if "contrôle des achats" in obs and a == "ventes"
            else "inconnue"
            if not d["fonction"]
            else "pertinente",
            "besoin_ia": "deja_couvert" if couvert else "inconnu",
            "appui": appui,
            "lien": lien,
            "score_total": appui + lien,
            "justification_appui": obs if actif else motif,
            "justification_lien": gain if actif else motif,
            "hypotheses_indispensables": hypotheses,
            "preuves": refs,
            "admissible": admis,
            "motif_exclusion": motif,
        }
        notes.append(ev)
        liste.append(
            {
                k: ev[k]
                for k in ("angle", "appui", "lien", "pertinence_poste", "besoin_ia")
            }
            | {"tache": tache, "hypotheses": hypotheses}
        )
    choix = brief = None
    if not vide:
        calcul = sim.appel("classer_angles", {"candidats": liste, "parcours_id": pid})
        if "erreur" in calcul:
            return {
                "etat": "panne",
                "motif": "Classement indisponible",
                "resultat": None,
            }
        if g := calcul["gagnant"]:
            a = g["angle"]
            variante, gain, debut, fin, decision = OPTIONS[a]
            choix = {
                "angle_retenu": a,
                "variante_retenue": variante,
                "score_retenu": g["score"],
                "angles_finalistes": calcul["finalistes"],
                "methode_departage": calcul["methode"],
                "justification_selection": g["tache"],
                "benefice_principal": gain,
                "enjeu_dirigeant": gain,
            }
            prop = {
                "processus_metier": g["tache"],
                "point_depart": debut,
                "aboutissement": decision,
                "continuite_processus": f"Rapprocher {debut} avec {fin} avant la décision",
                "donnees_a_consolider": debut + " et " + fin,
                "methode_consolidation": "Relier les éléments par dossier et période",
                "valeur_consolidation": "Faire apparaître les écarts",
                "contribution_agent_ia": "Comparer les options selon les écarts observés",
                "regles_metier": "Respecter les priorités validées",
                "decision_humaine": decision,
                "resultat_attendu": gain,
                "indicateur_potentiel": None,
                "proposition_valeur": decision + " pour " + gain.lower(),
            }
            directives = {
                "orientation_discours": decision,
                "niveau_discours": None if niveau == "C" else "strategique",
                "element_accroche": g["tache"],
                "fait_personnalisation": {
                    "fait": officiel["extrait"],
                    "source": officiel["id"],
                }
                if niveau == "A"
                else None,
                "vocabulaire_recommande": [],
                "frein_a_considerer": None,
                "message_central": gain,
                "type_appel_action": {
                    "A": "presentation",
                    "B": "pertinence",
                    "C": "orientation",
                }[niveau],
                "points_a_eviter": ["Ne pas présumer des données disponibles"],
            }
            brief = {
                "angle_retenu": a,
                "variante_retenue": variante,
                "benefice_principal": gain,
                "niveau_personnalisation": niveau,
                "proposition": prop,
                "directives": directives,
            }
    contexte = {
        "synthese_entreprise": d["activite"],
        "synthese_destinataire": d["fonction"],
        "faits_determinants": [
            s["extrait"] for s in d["sources"] if s["type"] == "officiel"
        ],
        "indices_determinants": [],
        "hypotheses": [],
        "informations_manquantes": d.get("inconnues", []),
        "niveau_personnalisation": niveau if choix else None,
        "justification_niveau": d["fonction"] or "Fonction inconnue",
    }
    trace = {
        "version_profil_commercial": version,
        "version_regles_notation": "FR-012-v1",
        "references_sources": refs,
        "issue": "exploitable" if choix else "inexploitable",
        "motif_decision": obs,
    }
    r = {
        "dossier_justification": {
            "contexte": contexte,
            "evaluations": notes,
            "decision": choix,
            "tracabilite": trace,
        },
        "brief_commercial": brief,
    }
    verifier_decision(
        pid, DecisionInput.model_validate(d), DecisionResult.model_validate(r)
    )
    return {"etat": "ok", "motif": None, "resultat": r}
