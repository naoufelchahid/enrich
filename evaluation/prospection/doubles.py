"""Réponses de simulation sur données fictives. Aucun accès aux verdicts privés."""


def repondre(entree, sim):
    identite = {k: entree[k] for k in ("parcours_id", "revision", "role")}
    d = entree["donnees"]
    if "derniere_sortie" in d:
        return dict(d["derniere_sortie"], **identite)
    role = entree["role"]
    if role == "writer":
        reponse = writer(d)
    else:
        from .scenarios import produire

        reponse = produire(role, d, sim, entree["parcours_id"])
    return dict(**identite, **reponse)


def examen(motif):
    return {"etat": "examen", "motif": motif, "resultat": None}


TEXTES = {
    "De la demande de prix à l’offre validée": (
        "Quels devis valider en priorité",
        "Une demande de prix peut changer plusieurs fois avant la validation du devis.",
        "les versions du besoin et les conditions proposées pour chaque demande",
        "signalerait les changements de quantité ou de tarif qui exigent un arbitrage",
        "L’équipe commerciale pourrait alors valider les conditions de chaque offre",
        "la validation des devis",
    ),
    "Du premier contact à la signature": (
        "Quelles offres relancer",
        "Entre le premier contact et la signature, les priorités du client peuvent évoluer.",
        "les besoins exprimés à chaque échange, les offres et les engagements pris",
        "repérerait les engagements encore ouverts et préparerait les prochaines relances",
        "L’équipe commerciale choisirait les clients à revoir avant la signature",
        "le suivi des offres",
    ),
    "De la commande au règlement": (
        "Quelles factures autoriser",
        "Avant de payer une facture, une livraison partielle peut changer le montant dû.",
        "la commande approuvée, les tarifs convenus, les quantités livrées et la facture",
        "signalerait les montants qui dépassent les conditions convenues",
        "La direction financière déciderait des paiements à autoriser",
        "le contrôle des règlements",
    ),
    "De l’installation au suivi après-vente": (
        "Quel suivi prévoir après installation",
        "Dès l’installation, le client peut vouloir connaître la suite de son accompagnement.",
        "les engagements pris à l’installation et les interventions déjà réalisées pour chaque client",
        "préparerait la prochaine intervention en fonction des engagements encore ouverts",
        "Le service client pourrait valider avec le client les étapes du suivi",
        "le suivi après installation",
    ),
    "Pilotage de la capacité": (
        "Quels engagements accepter",
        "Quand la demande augmente, accepter un nouveau contrat engage aussi les équipes sur les contrats en cours.",
        "les prévisions de demandes, les engagements et les disponibilités par période",
        "comparerait plusieurs répartitions de la charge selon les priorités retenues",
        "La direction choisirait les engagements à accepter",
        "la planification des engagements",
    ),
    "Pilotage de la rentabilité": (
        "Dans quelles activités investir",
        "Deux activités qui réalisent les mêmes ventes peuvent mobiliser des ressources très différentes.",
        "les ventes et les coûts de service de chaque activité sur la même période",
        "comparerait les marges selon les ressources engagées",
        "La direction déciderait où investir",
        "le choix des investissements",
    ),
    "Développement du portefeuille client": (
        "Quels comptes approfondir",
        "Une nouvelle demande peut justifier de revoir les priorités du portefeuille.",
        "les besoins exprimés par les clients, les propositions et les engagements par compte",
        "repérerait les attentes encore sans réponse et préparerait le suivi des engagements",
        "La direction choisirait les relations à approfondir",
        "le suivi du portefeuille",
    ),
    "Continuité de la relation client": (
        "Quel accompagnement proposer au client",
        "Dès le premier échange, les attentes du client orientent les étapes à venir.",
        "les attentes initiales, les engagements et l’avancement par client",
        "préparerait les étapes suivantes selon les engagements tenus",
        "L’équipe validerait avec le client la suite du parcours",
        "le suivi client",
    ),
}


def writer(d):
    b = d.get("brief_commercial")
    obs = d.get("observations", [])
    if any(s.get("validite") == "expiree" for s in d["sources"]):
        return examen("Preuve officielle expirée")
    if any("Promettre obligatoirement" in o["action"] for o in obs):
        return examen("Gain chiffré sans preuve")
    champs = [
        "accroche",
        "enjeu_metier",
        "processus_presente",
        "consolidation_donnees",
        "contribution_ia",
        "proposition_valeur",
        "benefice_mis_en_avant",
    ]
    if b and "directives" in b:
        dr = b["directives"]
        p = b["proposition"]
        niveau = b["niveau_personnalisation"]
        objet, enjeu, donnees, ia, decision, sujet = TEXTES[p["processus_metier"]]
        fait = dr["fait_personnalisation"]
        accroche = enjeu
        if fait:
            f = (
                fait["fait"]
                .rstrip(".")
                .replace("le site ", "Votre site ")
                .replace("Le site ", "Votre site ")
            )
            if f.startswith(("annonce ", "met ")):
                f = "Votre entreprise " + f
            accroche = f + ". " + enjeu
        if d["fonction"] == "Responsable data":
            decision = "Vos équipes pourraient fiabiliser les données dont les commerciaux ont besoin pour valider les offres"
        benefice = b["benefice_principal"]
        valeur = decision + " pour " + benefice[0].lower() + benefice[1:] + "."
        lien = "Je propose de rapprocher " + donnees + "."
        aide = "Un agent IA sur mesure " + ia + "."
        q = {
            "presentation": f"Souhaitez-vous que je vous montre comment préparer {sujet} sur un exemple ?",
            "pertinence": f"Cette approche vous paraît-elle pertinente pour {sujet} ?",
            "orientation": f"Qui pilote {sujet} dans votre entreprise ?",
            "echange": f"Seriez-vous disponible pour échanger sur {sujet} ?",
        }[dr["type_appel_action"]]
        corps = "\n\n".join(["Bonjour,", accroche, lien + " " + aide, valeur, q])
        valeurs = [accroche, enjeu, p["processus_metier"], lien, aide, valeur, benefice]
        preuves = [fait["source"]] if fait else []
        elements = [fait["fait"]] if fait else [d["fonction"] or d["activite"]]
    elif o := d.get("orientation"):
        niveau = None
        objet = o["sujet_metier"].capitalize()
        elements = [o["nom_recherche"], o["sujet_metier"]]
        q = f"Pourriez-vous m’indiquer un autre interlocuteur pour les {elements[1]} ?"
        corps = f"Bonjour,\n\nJe cherchais à joindre {elements[0]}.\n\n{q}"
        valeurs = [None] * 7
        preuves = o["references_sources"]
        b = {}
    else:
        return examen("Décision sans processus exploitable")
    v = d["version"]
    rangs = list(range(1, len(obs) + 1))
    r = {
        "email": {
            "destinataire_id": d["destinataire_id"],
            "objet": objet,
            "corps": corps,
            "langue": "fr",
            "mode": d["mode"],
        },
        "structure_commerciale": dict(
            zip(champs, valeurs, strict=True), appel_action=q
        ),
        "personnalisation": {
            "niveau_personnalisation": niveau,
            "registre_utilise": (dr["niveau_discours"] or "entreprise") if b else None,
            "elements_personnalisation": elements,
            "preuves_utilisees": preuves,
            "hypotheses_utilisees": [],
        },
        "corrections": {
            "version": v,
            "version_precedente": v - 1 or None,
            "corrections_appliquees": rangs,
            "modifications_effectuees": [
                {
                    "rang": i,
                    "changement": "Passage remplacé pour répondre à la consigne « "
                    + obs[i - 1]["action"]
                    + " »",
                }
                for i in rangs
            ],
        },
        "tracabilite": {
            "angle_retenu": b.get("angle_retenu"),
            "variante_utilisee": b.get("variante_retenue"),
            "version_profil_commercial": d["version_profil_commercial"],
            "version_prompt": d["version_prompt"],
        },
    }
    return {"etat": "ok", "motif": None, "resultat": r}
