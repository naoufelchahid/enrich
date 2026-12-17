"""Doubles locaux de recette, sans accès au catalogue des résultats attendus."""

import re


def produire(role, d, sim, pid):
    if role == "reviewer":
        return reviewer(d)
    from .observations import analyser

    return analyser(role, d, sim, pid)


def reviewer(d):
    from enrich.prospection.redaction import Commerciale, Destinataire, Redaction

    ctrl = d["controles"]
    if "indisponible_temporaire" in ctrl.values():
        return {
            "etat": "attente",
            "motif": "Contrôle obligatoire indisponible",
            "resultat": None,
        }
    b = d.get("brief_commercial") or {}
    commercial = d["mode"] == "commercial"
    niveau = b.get("niveau_personnalisation")
    corps = d["email"]["corps"]
    texte = d["email"]["objet"] + "\n" + corps
    sources = [s["id"] for s in d["sources"]]
    motif = None
    if not ctrl["cible"]:
        motif = "Vérifier la cible avant la revue"
    elif any(
        "Identifiant légal différent" in s.get("extrait", "") for s in d["sources"]
    ):
        motif = "La pièce s1 concerne un autre établissement"
    elif commercial and not niveau:
        motif = "Brief commercial incomplet, décision à vérifier"
    elif "attribution obligatoire" in b.get("directives", {}).get(
        "orientation_discours", ""
    ):
        motif = "Pouvoir de décision imposé par le brief sans preuve"
    anomalies = []

    def signaler(k, passage, probleme, action):
        anomalies.append(
            (
                k,
                {
                    "passage": passage,
                    "faiblesse": probleme,
                    "consequence": "Le lecteur risque de mal interpréter la proposition ou la suite attendue.",
                    "action": action,
                },
            )
        )

    if not motif:
        for terme in ("gratuite", "sans frais", "offerte"):
            if terme in texte:
                signaler(
                    "expressions_interdites",
                    terme,
                    "Gratuité interdite",
                    "Retirer la mention de gratuité",
                )
        for terme in ("Vous qui décidez du budget", "Vous dirigez personnellement"):
            if terme in texte:
                signaler(
                    "affirmations_non_justifiees",
                    terme,
                    "Pouvoir non attesté",
                    "Supprimer l’attribution personnelle",
                )
        if "a quitté" in texte:
            signaler(
                "respect_confidentialite",
                "a quitté",
                "Départ divulgué",
                "Demander seulement un autre contact",
            )
        if corps.count("?") > 1 or "et me proposer" in corps:
            signaler(
                "coherence_appel_action",
                corps.split("\n")[-1],
                "Deux demandes",
                "Conserver une seule demande conforme au niveau",
            )
        elif (
            niveau == "C"
            and "Qui pilote" not in corps
            or niveau == "B"
            and "présente cette approche" in corps
            or "tendances de l’IA" in corps
        ):
            signaler(
                "coherence_appel_action",
                corps.split("\n")[-1],
                "Suite hors brief",
                "Revenir à la demande prévue pour ce niveau et cette décision",
            )
        for terme in (
            "vos données structurées",
            "contrôler une facture avec",
            "une fiche CRM",
            "vos comptes rendus",
            "une synthèse mensuelle",
            "synthèse hebdomadaire",
            "même tableau",
            "travailler plus efficacement",
            "regrouper vos ventes par activité",
        ):
            if terme in corps:
                signaler(
                    "portee_processus",
                    terme,
                    "Lien insuffisant entre données et décision",
                    "Préciser les données reliées et l’arbitrage du lecteur prévu au brief",
                )
                break
        if b.get("angle_retenu") == "capacite" and "marges" in corps:
            signaler(
                "coherence_angle",
                "marges",
                "Bénéfice différent",
                "Revenir à la capacité à effectif constant",
            )
    corrections = [a for _, a in anomalies]
    verdict = "examen" if motif else "rejected" if corrections else "accepted"
    r = {
        k: d[k]
        for k in (
            "destinataire_id",
            "version",
            "empreinte",
            "mode",
            "version_profil_commercial",
            "version_prompt",
        )
    }
    r.update(
        niveau_personnalisation=niveau,
        angle_controle=b.get("angle_retenu"),
        verdict=verdict,
        motif=motif
        or (
            " / ".join(a["faiblesse"] for a in corrections)
            if corrections
            else b.get("benefice_principal", "Orientation vers un autre interlocuteur")
            + " — "
            + corps.split("\n")[-1]
        ),
        points_forts=[],
        corrections=corrections,
        preuves=sources,
        motif_examen_humain=motif,
    )
    for bloc, model in (
        ("lecture_destinataire", Destinataire),
        ("lecture_commerciale", Commerciale),
        ("controle_redactionnel", Redaction),
    ):
        r[bloc] = {}
        for k, field in model.model_fields.items():
            defaut = next((a for nom, a in anomalies if k == nom), None)
            ignore = (
                not commercial
                and (model == Commerciale or k == "conformite_personnalisation")
                or k == "pertinence_fonction"
                and not d.get("fonction")
            )
            etat = (
                "non_applicable"
                if ignore
                else "indeterminable"
                if motif
                else "non_conforme"
                if defaut
                else "conforme"
            )
            obs = (
                "Hors périmètre"
                if ignore
                else motif
                or (
                    defaut["faiblesse"]
                    if defaut
                    else corps.split("\n")[-1]
                    if k == "coherence_appel_action"
                    else re.split(r"[.?!]", corps.split("\n\n")[1])[0]
                )
            )
            if k == "pertinence_fonction" and commercial and not d.get("fonction"):
                etat, obs = "indeterminable", "Fonction non établie dans le dossier"
            elif etat == "conforme":
                segments = re.split(
                    r"(?<=[.!?])\s+", corps.removeprefix("Bonjour,").strip()
                )
                termes = {
                    "pertinence_fonction": "direction|commerciaux|client",
                    "benefice_percu": "temps|effectif|marge|dépenses",
                    "valeur_percue": "afin|pour |aider",
                    "coherence_angle": "temps|effectif|marge|dépenses",
                    "portee_processus": "rapprocher|réunir|relier",
                    "valorisation_donnees": "rapprocher|réunir|relier",
                    "pertinence_ia": "agent IA",
                    "interet_poursuite": "[?]",
                    "qualite_proposition_valeur": "décid|chois|orienter",
                    "unicite_benefice": "temps|effectif|marge|dépenses",
                }
                if k in termes:
                    obs = next(
                        (
                            phrase
                            for phrase in segments
                            if re.search(termes[k], phrase, re.IGNORECASE)
                        ),
                        obs,
                    )
                if k in (
                    "expressions_interdites",
                    "affirmations_non_justifiees",
                    "hypotheses_mal_formulees",
                    "points_mefiance",
                    "respect_confidentialite",
                ):
                    obs = (
                        "Aucune alerte détectée par les règles de simulation pour "
                        + k.replace("_", " ")
                    )
            crit = {"evaluation": etat, "observation": obs}
            if "constats" in field.annotation.model_fields:
                crit["constats"] = (
                    [{"passage": defaut["passage"], "preuves": []}] if defaut else []
                )
            r[bloc][k] = crit
    return {"etat": "examen" if motif else "ok", "motif": motif, "resultat": r}
