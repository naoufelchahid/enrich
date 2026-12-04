"""Traiter un créneau historique ou une commande authentifiée du module Twenty."""
import argparse
import json
import sqlite3
from pathlib import Path
from .campagne import mode_campagne, texte
from .graphe import charger,simuler,empreinte
from .worker import traiter,initialiser
from .transport import eligible,envoyer,synchroniser


ACTIONS_KERIX = ("lancer", "reprendre", "lire_couverture", "ouvrir_part", "inspecter")


def traiter_commande_kerix(base, identifiant, commande):
    """Point de raccordement des traitements Kerix après autorisation."""
    raise NotImplementedError("Le traitement de cette commande Kerix reste à raccorder")


def executer(base,campagne):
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
        return traiter_commande_kerix(base, identifiant, commande)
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
