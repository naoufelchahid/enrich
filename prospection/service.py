"""Traiter un créneau historique ou une commande authentifiée du module Twenty."""
import argparse
import json
import os
import sqlite3
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from .campagne import JOURS, mode_campagne, texte, valider_horaires
from .collecte import Apify
from .couverture import domaines, kerix
from .couverture.journal import initialiser as initialiser_journal, transaction_immediate
from .graphe import charger,simuler,empreinte
from .worker import traiter,initialiser
from .transport import eligible,envoyer,synchroniser


ACTIONS_KERIX = ("lancer", "reprendre", "lire_couverture", "ouvrir_part", "inspecter")
CRENEAU_PAR_DEFAUT = {"fuseau": "Africa/Casablanca", "jours_actifs": JOURS,
                      "heure_debut": "08:00", "heure_fin": "17:00",
                      "intervalle_minutes": 10, "contacts_par_creneau": 4}


def lire_page_kerix(rubrique, curseur):
    """Interroger l'adaptateur de pagination configuré côté service."""
    adresse = os.environ["ENRICH_LECTEUR_KERIX_URL"]
    separateur = "&" if "?" in adresse else "?"
    parametres = urlencode({"rubrique": rubrique, "curseur": curseur})
    with urlopen(adresse + separateur + parametres, timeout=30) as reponse:
        return json.load(reponse)


def _enregistrer_collecte(base, identifiant, commande, version_graphe):
    rubrique = commande.get("rubrique")
    with transaction_immediate(base):
        existante = base.execute("SELECT rubrique FROM campagnes_kerix WHERE identifiant=?", (identifiant,)).fetchone()
        pagination = base.execute("SELECT rubrique FROM pagination_kerix WHERE campagne=?", (identifiant,)).fetchone()
        if any(ligne and ligne[0] != rubrique for ligne in (existante, pagination)):
            raise ValueError("La campagne Kerix est déjà associée à une autre rubrique")
        if existante:
            return
        brief = commande.get("brief")
        if not texte(rubrique) or not isinstance(brief, dict) or not texte(brief.get("raison")):
            raise ValueError("Rubrique Kerix et raison du brief obligatoires")
        recherche = commande.get("recherche_metier", False)
        if type(recherche) is not bool:
            raise ValueError("recherche_metier doit être un booléen")
        creneau = {champ: commande.get(champ, defaut) for champ, defaut in CRENEAU_PAR_DEFAUT.items()}
        valider_horaires(creneau)
        base.execute("""INSERT INTO campagnes_kerix
            (identifiant, version_graphe, rubrique, brief, empreinte_brief, recherche_metier, creneau)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (identifiant, version_graphe, rubrique, json.dumps(brief), empreinte(brief),
             json.dumps(recherche), json.dumps(creneau)))


def _lire_collecte(base, identifiant, instantane=None, dossiers=None):
    configuration = base.execute("""SELECT rubrique, brief, recherche_metier, creneau
        FROM campagnes_kerix WHERE identifiant=?""", (identifiant,)).fetchone()
    if configuration is None:
        pagination = base.execute("SELECT rubrique FROM pagination_kerix WHERE campagne=?",
                                  (identifiant,)).fetchone()
        if pagination is None:
            return {"identifiant": identifiant, "etat_collecte": "non_lancee"}
        parametres = {"rubrique": pagination[0]}
    else:
        rubrique, brief, recherche, creneau = configuration
        recherche = json.loads(recherche)
        if isinstance(recherche, dict):
            recherche = recherche.get("recherche_browsentic")
        parametres = {
            **CRENEAU_PAR_DEFAUT, **json.loads(creneau),
            "rubrique": rubrique, "brief": json.loads(brief), "recherche_metier": recherche is True,
        }
    vue = {"identifiant": identifiant, "parametres": parametres}
    if instantane is None:
        instantane = kerix.lire_instantane(base, identifiant)
    if instantane is None:
        pages, entreprises = base.execute("""SELECT
            (SELECT count(*) FROM pages_kerix WHERE campagne=?),
            count(DISTINCT f.value->>'id')
            FROM pages_kerix p, json_each(p.fiches) f WHERE p.campagne=?""",
            (identifiant, identifiant)).fetchone()
        return dict(vue, etat_collecte="en_cours",
                    progression={"pages_lues": pages, "entreprises_recensees": entreprises})
    fiches = instantane["fiches"]
    if dossiers is None:
        dossiers = domaines.lire_dossiers(base, identifiant, fiches)
    lignes = []
    for fiche in fiches:
        dossier = dossiers[fiche["id"]]
        lignes.append({
            "reference_kerix": fiche["id"], "nom": fiche["nom"],
            "domaine": dossier["domaine"],
            "categorie": "sans_contact" if dossier["domaine"] else "sans_domaine",
            "dernier_passage": dossier["etape"], "motif": dossier["motif"],
            "prochaine_action": dossier["prochaine_action"],
        })
    return dict(vue, etat_collecte="figee", effectif_depart=instantane["effectif"], dossiers=lignes)


def traiter_commande_kerix(base, identifiant, commande, *, lire_page=None, fournisseur_serp=None,
                           agent_serp=None, horloge=None, version_graphe="collecte-kerix-v1"):
    """Lancer ou lire la collecte après autorisation du workspace."""
    action = commande["action"]
    if action not in ("lancer", "lire_couverture"):
        raise NotImplementedError("Le traitement de cette commande Kerix reste à raccorder")
    initialiser_journal(base)
    if action == "lire_couverture":
        return _lire_collecte(base, identifiant)

    _enregistrer_collecte(base, identifiant, commande, version_graphe)
    campagne = {"identifiant": identifiant, "rubrique": commande["rubrique"]}
    try:
        instantane = kerix.collecter(base, campagne, lire_page or lire_page_kerix, horloge=horloge)
    except OSError:
        return _lire_collecte(base, identifiant)
    fiches = instantane["fiches"]
    dossiers = domaines.lire_dossiers(base, identifiant, fiches)
    # Les dossiers déjà jugés restent éligibles à une réévaluation des preuves conservées.
    if any(d["etat_resolution"] == "a_confirmer" or d["etape"] == "serp" for d in dossiers.values()):
        if fournisseur_serp is None:
            fournisseur_serp = Apify(os.environ["APIFY_TOKEN"])
        dossiers = domaines.resoudre(base, campagne, fiches, fournisseur_serp,
                                     horloge=horloge, agent=agent_serp)
    return _lire_collecte(base, identifiant, instantane, dossiers)


def executer(base, campagne, **adaptateurs_kerix):
    """Recevoir la campagne du service et le workspace issu de la session Twenty.

    Seul le sous-dictionnaire `commande` est fourni par le demandeur du module.
    """
    mode = mode_campagne(campagne)
    if mode == "kerix":
        workspace = campagne.get("workspace")
        if not texte(workspace) or campagne.get("workspace_authentifie") != workspace:
            raise PermissionError("La session Twenty doit appartenir au workspace de la campagne")
        commande = campagne.get("commande")
        if not isinstance(commande, dict) or commande.get("action") not in ACTIONS_KERIX:
            raise ValueError("Action du module Kerix inconnue")
        identifiant = campagne.get("identifiant")
        if not texte(identifiant) or commande.get("identifiant") != identifiant:
            raise PermissionError("La commande doit viser la campagne du service")
        if "workspace" in commande or "workspace_authentifie" in commande:
            raise PermissionError("Le workspace de la commande doit venir de la session Twenty")
        if "version_graphe" in campagne:
            adaptateurs_kerix["version_graphe"] = campagne["version_graphe"]
        return traiter_commande_kerix(base, identifiant, commande, **adaptateurs_kerix)
    if "commande" in campagne:
        raise PermissionError("Les commandes du module exigent une campagne Kerix")

    nom=campagne["identifiant"]
    initialiser(base)
    base.execute("CREATE TABLE IF NOT EXISTS simulations(cle TEXT PRIMARY KEY, contenu TEXT)")
    def etats():
        for url,crm in base.execute("SELECT identite,twenty_id FROM decisions WHERE campagne=? AND twenty_id IS NOT NULL ORDER BY identite",(nom,)).fetchall():
            if base.execute("SELECT 1 FROM expeditions WHERE campagne=? AND personne=?",(nom,crm)).fetchone():
                continue
            entree=charger(base,campagne,url)
            if not eligible(entree,entree["qualification"]["email"]):
                continue
            cle=empreinte(entree)
            ligne=base.execute("SELECT contenu FROM simulations WHERE cle=?",(cle,)).fetchone()
            if ligne:
                yield json.loads(ligne[0])
            else:
                etat=simuler(entree)
                with base:
                    base.execute("INSERT OR IGNORE INTO simulations VALUES(?,?)",(cle,json.dumps(etat)))
                yield etat
    traiter(base,campagne,etats(),eligible,envoyer,synchroniser)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("campagne",type=Path);p.add_argument("base")
    a=p.parse_args()
    import fcntl
    with open(str(Path(a.base).resolve())+".worker.lock","a") as verrou:
        try:
            fcntl.flock(verrou,fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(0)
        with sqlite3.connect(a.base) as db:
            campagne = json.loads(a.campagne.read_text())
            campagne.pop("workspace_authentifie", None)
            executer(db, campagne)
