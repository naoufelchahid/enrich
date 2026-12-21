"""Un passage de l'essai. Ni transport SMTP ni connecteur d'invitation."""

import fcntl
import json
import os
import subprocess
from datetime import UTC, datetime

from enrich.config import Settings
from enrich.crm import Twenty, email_key
from enrich.storage import Store

from .brouillons import (
    BOITE,
    Examen,
    catalogue,
    ecrire,
    empreinte,
    lire,
    motif,
    prochaine,
)
from .graphes_brouillons import preparer
from .outils_brouillons import CollecteInterrompue
from .ressources_brouillons import RevueInterrompue

SIGNATURE = (
    "Chahid Naoufel\n"
    "Consultant en transformation digitale, Data et IA\n"
    "Contexte Lab\n"
    "+212 7 64 47 69 26\n"
    "contextelab.ma\n"
    f"{BOITE}\n"
    "linkedin.com/in/naoufel-chahid"
)


def thunderbird(nom, **arguments):
    if nom not in {"listAccounts", "listFolders", "searchMessages", "saveDraft"}:
        raise ValueError()
    if nom == "saveDraft" and (
        set(arguments) != {"from", "subject", "body", "isHtml", "includeSignature"}
        or arguments["from"] != BOITE
        or arguments["isHtml"] is not False
        or arguments["includeSignature"] is not False
    ):
        raise ValueError()
    req = [
        {
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "Enrich-Brouillons", "version": "1"},
            },
        },
        {"method": "notifications/initialized", "params": {}},
        {
            "id": 2,
            "method": "tools/call",
            "params": {"name": nom, "arguments": arguments},
        },
    ]
    p = subprocess.run(
        [os.environ["ENRICH_NODE"], os.environ["ENRICH_THUNDERBIRD_BRIDGE"]],
        text=True,
        input="".join(json.dumps(dict(jsonrpc="2.0", **x)) + "\n" for x in req),
        capture_output=True,
        check=True,
        timeout=160,
    )
    rep = next(
        r["result"] for r in map(json.loads, p.stdout.splitlines()) if r.get("id") == 2
    )
    if rep.get("isError"):
        raise RuntimeError()
    return json.loads(rep["content"][0]["text"])


def dossiers():
    comptes = thunderbird("listAccounts")
    (compte,) = [
        c["id"] for c in comptes if any(i["email"] == BOITE for i in c["identities"])
    ]
    folders = thunderbird("listFolders")
    (brouillon,) = [
        f["path"] for f in folders if f["type"] == "drafts" and f["accountId"] == compte
    ]
    envoyes = [f for f in folders if f["type"] == "sent"]
    if not {c["id"] for c in comptes if c["type"] == "imap"} <= {
        f["accountId"] for f in envoyes
    }:
        raise RuntimeError()
    return brouillon, envoyes


def antecedent(adresse, envoyes):
    for f in envoyes:
        r = thunderbird(
            "searchMessages", query=adresse, folderPath=f["path"], countOnly=True
        )
        if r.get("truncated") or type(r.get("count")) != int:
            raise RuntimeError()
        if r["count"]:
            return True
    return False


def controler(settings, l):
    c = Twenty(settings).client
    with c:
        p = (
            c.get("people/" + l["id"], params={"depth": 0})
            .raise_for_status()
            .json()["data"]["person"]
        )
        camp = (
            c.get("sectorCampaigns/" + l["origine"])
            .raise_for_status()
            .json()["data"]["sectorCampaign"]
        )
    if (
        p["id"] != l["id"]
        or email_key(p) != l["adresse"]
        or p["prospectingUnsubscribed"] not in (False, None)
        or p["sectorSendStatus"] != "PENDING"
        or p.get("prospectionStatus") not in (None, "NONE")
        or p.get("companyId") != l["entreprise"]
        or p.get("jobTitle") != l["poste"]
        or p["name"] != l["identite"]
        or p.get("campaignStatus") != l["statut"]
        or camp["campaignState"] != "succeeded"
        or camp["authorizedAccount"] != settings.account_id
        or l["id"] not in camp["createdPeople"]
    ):
        return "Fiche modifiée ou exclue", None
    dossier, envoyes = dossiers()
    if antecedent(l["adresse"], envoyes):
        return "Adresse déjà présente dans les messages envoyés", None
    return "", dossier


def deposer(l, dossier):
    r = thunderbird(
        "saveDraft",
        **{
            "from": BOITE,
            "subject": l["objet"],
            "body": l["corps"].rstrip() + "\n\n-- \n" + SIGNATURE,
            "isHtml": False,
            "includeSignature": False,
        },
    )
    if r.get("success") is not True or r.get("folderPath") != dossier:
        raise RuntimeError()


def passage(store, settings, horloge=lambda: datetime.now(UTC)):
    espace = settings.workspace_id
    with store.transaction() as db:
        e = lire(db, espace)
        if not e.actif or e.en_cours or prochaine(e, horloge()) > horloge():
            return
        id = e.options.choix[0]
        version = e.version
    l = next((x for x in catalogue(settings) if x["id"] == id), None)
    resultat = {}
    refus = "Fiche retirée ou modifiée"
    if l and empreinte(l, e.options.approche) == e.empreintes[id]:
        with store.transaction() as db:
            refus = motif(db, e, l)
        if not refus:
            refus, dossier = controler(settings, l)
        if not refus:
            with store.transaction() as db:
                if (
                    lire(db, espace).version != version
                    or prochaine(e, horloge()) > horloge()
                ):
                    return
            resultat = preparer(settings, l, e.options, horloge())
            refus = resultat.get("refus", "")
            if not refus:
                refus, dossier = controler(settings, l)
    with store.transaction() as db:
        e = lire(db, espace)
        if e.version != version or not e.actif or prochaine(e, horloge()) > horloge():
            return
        if resultat:
            e.traces[id] = resultat["runs"]
            if "pattern" in resultat:
                e.decisions[id] = {
                    k: resultat[k]
                    for k in (
                        "axe", "pattern", "justification", "secteur",
                        "ligne_directrice", "intention", "combinaison",
                    )
                    if k in resultat
                }
            if "angle" in resultat:
                e.angles[id] = resultat["angle"]
        refus = refus or motif(db, e, l)
        if refus:
            e.dernier = horloge().timestamp()
            e.refus[id] = refus
            if "examen" in resultat:
                e.examens[id] = Examen(empreinte=e.empreintes[id], **resultat["examen"])
            e.options.choix.remove(id)
            e.actif = bool(e.options.choix)
            ecrire(db, espace, e)
            return
        # Persisté avant l'appel. Une perte d'accusé impose un contrôle manuel.
        e.en_cours = id
        e.actif = False
        e.incident = (
            "Dépôt en cours ou incertain. Vérifiez Brouillons avant toute reprise."
        )
        ecrire(db, espace, e)
        version = e.version
    deposer(resultat, dossier)
    with store.transaction() as db:
        e = lire(db, espace)
        if e.en_cours != id:
            raise RuntimeError()
        e.en_cours = e.incident = ""
        e.dates[id] = horloge().timestamp()
        e.options.choix.remove(id)
        e.actif = bool(e.options.choix) and e.version == version
        ecrire(db, espace, e)


if __name__ == "__main__":
    settings = Settings.from_env()
    verrou = (settings.data_dir / "brouillons.lock").open("a")
    try:
        fcntl.flock(verrou, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit(0) from None
    store = Store(settings.database_path)
    try:
        passage(store, settings)
    except Exception as exc:  # noqa: BLE001 - mettre en pause après toute panne du contrôle
        with store.transaction() as db:
            e = lire(db, settings.workspace_id)
            if e.actif:
                e.actif = False
                e.incident = (
                    str(exc)
                    if isinstance(exc, (CollecteInterrompue, RevueInterrompue))
                    else "Contrôle interrompu. Vérifiez Twenty et Thunderbird avant de reprendre."
                )
                ecrire(db, settings.workspace_id, e)
        raise SystemExit(1) from None
