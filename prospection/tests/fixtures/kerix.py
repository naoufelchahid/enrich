"""Jeux hors ligne du guide de recette Kerix.

SC-001/002 : population() et sa variante au_dessus. SC-003 : domaines().
SC-004/005 : arbitrages(). SC-006 : sans_linkedin(). SC-007 : reprise().
SC-008 : edition() et expedition(). Chaque fabrique renouvelle ses données
et ses compteurs d'appels. Les identifiants GROUPES servent d'oracle de vue.

>>> jeu = population()
>>> refs = [f["id"] for page in jeu["pages"].values() for f in page["fiches"]]
>>> len(refs), len(set(refs)), [len(g) for g in GROUPES.values()]
(101, 100, [32, 13, 10, 25, 20])
>>> set(refs) == set().union(*GROUPES.values())
True
>>> [c["entreprise"] for c in jeu["decouvrir"](["K033"])]
['K033', 'HORS']
"""

from datetime import datetime, timezone
from itertools import chain, repeat
from unittest.mock import Mock

RUBRIQUE = "https://kerix.example/rubriques/ateliers"
BRIEF = "Proposer un suivi de production à la personne responsable de l’atelier."
PRIMAIRE = "bounceverify~bounceverify-email-verifier"
SECONDAIRE = "mambalabs~email-verifier"


def horloge():
    """Jeudi à 10 h à Casablanca, dans le créneau de la campagne."""
    return datetime(2026, 12, 3, 9, tzinfo=timezone.utc)


def hors_creneau():
    return horloge().replace(hour=20)


def campagne(identifiant):
    return {"identifiant": identifiant, "rubrique": RUBRIQUE, "brief": {"raison": BRIEF},
            "fuseau": "Africa/Casablanca", "jours_actifs": ["jeudi"],
            "heure_debut": "08:00", "heure_fin": "17:00"}


def _ids(debut, fin):
    return tuple(f"K{i:03}" for i in range(debut, fin + 1))


GROUPES = {
    "decideur": _ids(1, 32),
    "repli": _ids(33, 45),
    "generique": _ids(46, 55),
    "sans_contact": _ids(56, 80),
    "sans_domaine": _ids(81, 100),
}


def _site(ref):
    return f"https://atelier-{ref.lower()}.example"


def _fiche(ref, site=True):
    return {"id": ref, "fiche": f"https://kerix.example/fiches/{ref}",
            "nom": f"Atelier {ref}", "ville": "Meknès", "activite": "Usinage",
            "site": _site(ref) if site else None}


def _pages(fiches):
    # La fiche en fin de première page réapparaît en tête de la suivante.
    milieu = len(fiches) // 2
    return {1: {"fiches": fiches[:milieu], "suivante": 2},
            2: {"fiches": [f.copy() for f in fiches[milieu - 1:]], "suivante": None}}


def lecteur_kerix(pages, *, interrompre=False):
    """Double appelé avec le curseur, initialement 1. Une coupure précède la page 2."""
    def lire(curseur):
        nonlocal interrompre
        if curseur == 2 and interrompre:
            interrompre = False
            raise ConnectionError("Lecture de la deuxième page interrompue")
        return pages[curseur]
    return Mock(side_effect=lire)


def _personne(ref, lettre):
    nom, fonction, alias = {
        "A": ("Salma Tazi", "Directrice d’usine", "salma.tazi"),
        "B": ("Idriss Rami", "Coordinateur de production", "idriss.rami"),
    }[lettre]
    return {"entreprise": ref, "id": f"{ref}-{lettre}", "nom": nom, "fonction": fonction,
            "email": f"{alias}@atelier-{ref.lower()}.example", "source": _site(ref) + "/equipe",
            "extrait": f"{nom} occupe le poste de {fonction} chez Atelier {ref}."}


def _generique(ref):
    return {"entreprise": ref, "email": f"contact@atelier-{ref.lower()}.example",
            "source": _site(ref) + "/contact"}


def _rang(personne, role):
    motif = ("Dirige l’atelier visé par le brief." if role == "decideur"
             else "Coordonne la production, sans autorité de décision établie.")
    return {"entreprise": personne["entreprise"], "candidat": personne["id"],
            "role": role, "motif": motif, "source": personne["source"]}


def _verdict(personne, statut, *, acteur=PRIMAIRE, moteur="BounceVerify", catch_all=False):
    email = personne["email"]
    smtp = {"valid": True, "invalid": False, "unknown": None}[statut]
    return {"email": email, "status": statut, "smtp_valid": smtp, "is_catch_all": catch_all,
            "is_disposable": False, "is_role_based": False, "is_free_provider": False,
            "acteur": acteur, "moteur": moteur,
            "preuve_individuelle": {"email": email, "smtp": "250 OK"}
            if smtp and not catch_all else None}


def _second(personne, statut, moteur="NeverBounce", **risques):
    return _verdict(personne, statut, acteur=SECONDAIRE, moteur=moteur, **risques)


def _resultat_officiel(ref):
    fiche = _fiche(ref)
    return {"entreprise": ref, "url": fiche["site"], "titre": fiche["nom"],
            "extrait": f"{fiche['nom']} — Usinage à Meknès."}


def population(*, au_dessus=False):
    """100 dossiers par clé Kerix. K056 permet une lecture avant et après le dernier lot."""
    fiches, dossiers = [], {}
    for i in range(1, 101):
        ref = f"K{i:03}"
        fiches.append(_fiche(ref, site=i < 80))
        dossier = {"serp": [], "decouverte": [], "classement": [], "recherche_2": [],
                   "recherche_3": [], "verification_1": [], "verification_2": []}
        dossiers[ref] = dossier
        if i == 80:
            dossier["serp"] = [_resultat_officiel(ref)]
        if i == 1 or 46 <= i <= 55:
            dossier["decouverte"].append(_generique(ref))
        second_avis = i in (56, 57)
        if i <= 45 or (au_dessus and 46 <= i <= 51) or second_avis:
            repli = 33 <= i <= 45
            personne = _personne(ref, "B" if repli else "A")
            dossier["decouverte"].append(personne)
            dossier["classement"].append(_rang(personne, "repli" if repli else "decideur"))
            dossier["verification_1"] = [_verdict(personne, "unknown" if second_avis else "valid")]
            if second_avis:
                dossier["verification_2"] = [_second(personne, "unknown")]

    exterieure = _personne("HORS", "A")

    def decouvrir(membres):
        # Même un lot ciblé peut recevoir une ligne sans rapport avec ses entrées.
        return [c for ref in membres for c in dossiers[ref]["decouverte"]] + [exterieure]

    return {"campagne": campagne("seuil-haut" if au_dessus else "couverture"),
            "pages": _pages(fiches), "dossiers": dossiers,
            "hors_rubrique": exterieure, "decouvrir": Mock(side_effect=decouvrir)}


def domaines():
    """Une fiche avec site et trois recherches SERP, dont un incident reprenable."""
    fiches = [_fiche(ref, site=ref == "K001") for ref in _ids(1, 4)]
    return {"campagne": campagne("domaines"), "pages": _pages(fiches), "serp": {
        "K002": [_resultat_officiel("K002")],
        "K003": [{"entreprise": "K003", "titre": "Atelier K003", "url": f"https://{alias}.example",
                  "extrait": "Atelier K003 — fabrication, adresse non précisée."}
                 for alias in ("homonyme-est", "homonyme-ouest")],
        "K004": ConnectionError("SERP indisponible pour K004"),
    }}


def _crm(personne):
    ref = personne["entreprise"]
    return {"id": "personne-" + personne["id"], "externalId": personne["id"],
            "companyId": "societe-" + ref, "emails": {"primaryEmail": personne["email"]},
            "jobTitle": personne["fonction"], "campaignStatus": "READY_TO_MAIL"}


def _arbitrage(nom, premier, *, reserve=False, dernier=None, moteur="NeverBounce", catch_all=False):
    a, b = _personne("K001", "A"), _personne("K001", "B")
    candidats = [a, b] if reserve else [a]
    cible_finale = b if reserve else a
    return {"campagne": campagne(nom), "fiche": _fiche("K001"), "acquis": [],
            "decouverte": [*candidats, _generique("K001")], "recherche_2": [], "recherche_3": [],
            "classement": [_rang(a, "decideur")] + ([_rang(b, "repli")] if reserve else []),
            "verification_1": [_verdict(a, premier)], "moteur_secondaire": moteur,
            "verification_2": [] if dernier is None else [
                _second(cible_finale, dernier, moteur, catch_all=catch_all)]}


def arbitrages():
    """Campagnes indépendantes. Les acquis précèdent le premier lot payant."""
    cas = {
        "accepte": _arbitrage("accepte", "valid", reserve=True),
        "invalide": _arbitrage("invalide", "invalid", reserve=True, dernier="valid"),
        "deja_verifie": _arbitrage("deja_verifie", "valid", reserve=True),
        "avec_reserve": _arbitrage("avec_reserve", "unknown", reserve=True, dernier="valid"),
        "independant": _arbitrage("independant", "unknown", dernier="valid"),
        "identique": _arbitrage("identique", "unknown", dernier="valid", moteur="BounceVerify"),
        "inconnu": _arbitrage("inconnu", "unknown", dernier="valid", moteur=None),
        "indetermine": _arbitrage("indetermine", "unknown", dernier="unknown"),
        "catch_all": _arbitrage("catch_all", "unknown", dernier="valid", catch_all=True),
        "ligne_absente": _arbitrage("ligne_absente", "unknown"),
        "contradiction": _arbitrage("contradiction", "invalid"),
    }
    connu = cas["deja_verifie"]
    for personne, role in [(connu["decouverte"][1], "repli"), (connu["decouverte"][0], "decideur")]:
        connu["acquis"].append({"personne": personne, "role": role, "twenty": _crm(personne),
                                "verification": _verdict(personne, "valid")})
    # Avis antérieur sur A : le verdict invalide entrant contredit cet acquis.
    a = cas["contradiction"]["decouverte"][0]
    cas["contradiction"]["observations_anterieures"] = [_second(a, "valid")]
    return cas


def sans_linkedin():
    """Le contact officiel n'apparaît qu'à la recherche par domaine."""
    b = _personne("K001", "B")
    return {"campagne": campagne("sans-linkedin"), "fiche": _fiche("K001"),
            "decouverte": [_generique("K001")], "recherche_2": [], "recherche_3": [b],
            "navigateur": {b["source"]: b["extrait"]}, "classement": [_rang(b, "repli")],
            "verification_2": [_second(b, "valid")], "twenty": _crm(b)}


def reprise(coupure):
    """SC-007. Partager une instance entre les deux clients qui reprennent le même lot.

    Les pages de dataset sont indexées par offset. Les doubles Mock enregistrent
    aussi les appels en échec. Une réponse POST perdue laisse son objet distant
    consultable. Les rapprochements alternatifs portent la même entrée et date.
    """
    if coupure not in {"demarrage", "run", "dataset", "creation_crm"}:
        raise ValueError(coupure)
    personnes = [_personne(ref, "A") for ref in _ids(1, 5)]
    a, double, absent, illisible, autre = personnes
    entree = {"emails": [p["email"] for p in personnes]}
    run = {"id": "run-7", "defaultDatasetId": "dataset-7", "status": "SUCCEEDED",
           "acteur": PRIMAIRE, "moteur": "BounceVerify", "input": entree,
           "startedAt": horloge().isoformat()}
    autre_run = dict(run, id="run-8", defaultDatasetId="dataset-8")
    connu = _personne("K006", "B")
    trouvees = [_crm(connu)]

    def creer_personne(personne):
        crm = _crm(personne)
        trouvees.append(crm)
        if coupure == "creation_crm" and personne["id"] == a["id"]:
            raise ConnectionError("Réponse perdue après création dans Twenty")
        return {"data": {"createPerson": {"id": crm["id"]}}}

    def chercher_personne(identite):
        correspondances = [p for p in trouvees if p["externalId"] == identite]
        return {"data": {"people": correspondances}, "pageInfo": {"hasNextPage": False}}

    def lecture(nom, reponse):
        if coupure == nom:
            erreur = ConnectionError("Lecture interrompue : " + nom)
            return Mock(side_effect=chain([erreur], repeat(reponse)))
        return Mock(return_value=reponse)

    demarrer = Mock(return_value={"data": run})
    if coupure == "demarrage":
        demarrer.side_effect = ConnectionError("Réponse de démarrage perdue")
    elif coupure == "run":
        demarrer.return_value = {"data": dict(run, status="RUNNING")}

    return {"campagne": campagne("reprises"), "candidats": personnes,
            "acquis": {"personne": connu, "twenty": _crm(connu), "verification": _second(connu, "valid")},
            "lot_vide": [], "entree": entree, "sans_ligne": absent["id"],
            "demarrer": demarrer,
            "rapprochements": {"unique": [run], "ambigu": [run, autre_run], "absent": []},
            "lire_run": lecture("run", {"data": run}),
            "pages_dataset": {
                0: Mock(return_value=[_verdict(autre, "valid"), _verdict(double, "valid")]),
                2: lecture("dataset", [_verdict(double, "valid"), {"email": illisible["email"]},
                                       _verdict(a, "valid")]),
                5: Mock(return_value=[])},
            "creer_personne": Mock(side_effect=creer_personne),
            "chercher_personne": Mock(side_effect=chercher_personne)}


def edition(variante):
    """SC-008. Injecter entree, redacteur, relecteur et chercheur dans simuler().

    Le navigateur lit les pages par URL. Les versions successives du rédacteur
    et du relecteur sont consommées à chaque appel, y compris après correction.
    """
    if variante not in {"profil_seul", "insuffisante", "indisponible", "corrigee",
                        "epuisee", "approuvee", "bloquee"}:
        raise ValueError(variante)
    # Même sérialisation que le chargeur historique pour les versions de preuve.
    from prospection.graphe import PATTERN, empreinte

    jeu = sans_linkedin()
    b, = jeu["recherche_3"]
    ref = b["entreprise"]
    camp = campagne("edition-" + variante)
    profil = {"nom": b["nom"], "poste": b["fonction"], "source": b["source"],
              "employeur": {"id": ref, "nom": jeu["fiche"]["nom"], "site": _site(ref)},
              "email": b["email"], "extrait": b["extrait"]}
    version = empreinte(profil)
    entree = {"profil": profil, "profil_version": version, "identite": b["id"], "entreprise": ref,
              "twenty_id": jeu["twenty"]["id"], "companyId": jeu["twenty"]["companyId"],
              "qualification": {"verdict": "correspond", "email": b["email"], "profil_sha256": version,
                                "preuve_adresse": "/email", "preuve_employeur": "/employeur"},
              "verification": {"verdict": "accepte", "brut": jeu["verification_2"][0]},
              "brief": camp["brief"], "brief_version": empreinte(camp["brief"]),
              "pattern": PATTERN, "pattern_version": empreinte(PATTERN), "graphe_version": "recette-v1",
              "recherche_browsentic": variante != "profil_seul"}
    site = profil["employeur"]["site"]
    metier = site + "/production"
    fait = "L’atelier suit ses ordres de fabrication."
    pages = {site: "Atelier K001, usinage à Meknès.", b["source"]: b["extrait"], metier: fait}
    if variante == "insuffisante":
        pages = dict.fromkeys(pages, "Présentation en construction.")
    navigateur = Mock(side_effect=ConnectionError("Navigateur indisponible")
                      if variante == "indisponible" else pages.__getitem__)

    def rechercher(_entree):
        note = {"entreprise": profil["employeur"]["nom"], "personne": b["nom"], "faits": [], "limites": ""}
        try:
            extraits = {url: navigateur(url) for url in pages}
        except ConnectionError as erreur:
            return dict(note, statut="incident_technique", limites=str(erreur))
        if variante == "insuffisante":
            return dict(note, statut="insuffisant", limites="Fonction actuelle non établie.")
        return dict(note, statut="documente", faits=[
            {"source": metier, "extrait": extraits[metier], "fait": fait}])

    def brouillon(chemin, fait_cite, objet):
        return {"objet": objet, "corps": f"Bonjour Idriss,\n{fait_cite} Comment organisez-vous ce suivi ?",
                "preuves": [{"chemin": chemin, "fait": fait_cite}]}

    bon = brouillon("/recherche/faits/0/fait", fait, "Suivi de production")
    if variante == "profil_seul":
        bon = brouillon("/extrait", b["extrait"], "Coordination de la production")
    invalide = brouillon("/recherche/faits/9/fait", fait, "Suivi en atelier")
    approuve = {"verdict": "approuve", "motif": "Identité et proposition cohérentes."}
    textes, revues = [bon], [approuve]
    if variante == "corrigee":
        textes, revues = [invalide, bon], [approuve, approuve.copy()]
    elif variante == "epuisee":
        textes = [invalide, bon, brouillon("/extrait", b["extrait"], "Organisation de l’atelier")]
        revues = [approuve, {"verdict": "a_corriger", "motif": "Préciser la question."},
                  {"verdict": "a_corriger", "motif": "Relier la question au suivi de production."}]
    elif variante == "bloquee":
        revues = [{"verdict": "bloque", "motif": "Proposition inadaptée au destinataire."}]
    elif variante in {"insuffisante", "indisponible"}:
        textes, revues = [], []
    return {"campagne": camp, "entree": entree, "generique": jeu["decouverte"][0],
            "twenty": jeu["twenty"], "navigateur": navigateur, "chercheur": Mock(side_effect=rechercher),
            "redacteur": Mock(side_effect=textes), "relecteur": Mock(side_effect=revues)}


def expedition(panne=None):
    """Doubles injectables dans traiter(). call_args_list conserve chaque remise."""
    recu = {"success": True, "messageId": "recette-008@transport.example"}
    if panne not in {None, "incertain", "synchronisation"}:
        raise ValueError(panne)
    transmettre = (Mock(side_effect=TimeoutError("Réponse perdue après transmission"))
                   if panne == "incertain" else Mock(return_value=recu))
    synchroniser = (Mock(side_effect=[ConnectionError("Twenty indisponible"), None])
                    if panne == "synchronisation" else Mock(return_value=None))
    return {"transmettre": transmettre, "synchroniser": synchroniser}
