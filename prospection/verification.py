"""Interpréter les candidats HarvestAPI et les résultats BounceVerify."""
from subprocess import SubprocessError
from urllib.parse import urlsplit

from .couverture import lots
from .couverture.journal import (boite_de_service, candidats_archives, decisions_rattachees, est_campagne_kerix,
                                 initialiser, references_par_adresse, transaction_immediate,
                                 version_profils_campagne)


ACTEUR = "bounceverify~bounceverify-email-verifier"
LIMITE = 5000


def candidats(profil):
    lignes = profil.get("emails", [])
    if lignes is None:
        return []
    if not isinstance(lignes, list):
        raise ValueError("Format HarvestAPI inattendu")
    adresses = set()
    for ligne in lignes:
        if not isinstance(ligne, dict) or not isinstance(ligne.get("email"), str):
            raise ValueError("Adresse HarvestAPI illisible")
        adresses.add(ligne["email"].strip().casefold())
    return sorted(adresses - {""})


def qualifier(profil):
    """Rattacher une seule adresse à un employeur actuel avec ses preuves."""
    preuves = []
    adresses = candidats(profil)
    for i, poste in enumerate(profil.get("currentPosition") or []):
        fin = (poste.get("endDate") or {}).get("text")
        if fin and fin.casefold() not in {"present", "présent", "aujourd’hui"}:
            continue
        site = (poste.get("company") or {}).get("website") or ""
        domaine = urlsplit(site if "://" in site else "//" + site).hostname
        if not domaine:
            continue
        domaine = domaine.removeprefix("www.").rstrip(".")
        if domaine in {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com", "live.com"}:
            continue
        for adresse in adresses:
            if adresse.count("@") != 1 or adresse.partition("@")[2] != domaine:
                continue
            index = next(j for j, ligne in enumerate(profil["emails"])
                         if ligne["email"].strip().casefold() == adresse)
            preuves.append({"email": adresse, "domaine": domaine,
                            "preuve_adresse": f"/emails/{index}/email",
                            "preuve_employeur": f"/currentPosition/{i}/company/website"})
    if len(preuves) == 1:
        return {"verdict": "correspond", **preuves[0]}
    return {"verdict": "indetermine", "motif": "ambiguïté" if preuves else "aucun domaine attesté"}


def qualifier_profil_kerix(profil, qualification=qualifier):
    """Un profil fournisseur illisible ne fournit aucune preuve de rattachement."""
    try:
        decision = qualification(profil)
        if decision["verdict"] == "correspond" and boite_de_service(decision["email"]):
            return {"verdict": "indetermine", "motif": "boîte de service"}
        return decision
    except (OSError, RuntimeError, SubprocessError) as erreur:
        return {"verdict": "attente_technique", "motif": str(erreur)}
    except (ValueError, TypeError, AttributeError):
        return {"verdict": "indetermine", "motif": "qualification du profil inexploitable"}


def candidats_employeur_actuel(profil):
    decision = qualifier(profil)
    return [decision["email"]] if decision["verdict"] == "correspond" else []


def verdict(ligne):
    risques = ("is_catch_all", "is_disposable", "is_role_based", "is_free_provider")
    if not ligne or any(type(ligne.get(k)) is not bool for k in (*risques, "smtp_valid")):
        return "attente_technique"
    statut = ligne.get("status")
    if statut == "risky" and any(ligne[k] for k in risques):
        return "rejete"
    if statut == "valid" and ligne["smtp_valid"]:
        return "rejete" if any(ligne[k] for k in risques) else "accepte"
    if statut == "invalid" and not ligne["smtp_valid"]:
        return "rejete"
    return "attente_technique"


def _controler(fournisseur, db, cle, adresses):
    recus = dict.fromkeys(adresses)
    vus = set()
    for ligne in fournisseur.lignes(db, cle, ACTEUR, {
            "emails": adresses, "concurrency": 10, "timeoutSecs": 120, "skipInvalidSyntax": True}):
        if not isinstance(ligne, dict):
            continue
        adresse = str(ligne.get("email", "")).strip().casefold()
        if adresse in recus:
            recus[adresse] = None if adresse in vus else ligne
            vus.add(adresse)
    return {a: {"verdict": verdict(ligne), "brut": ligne} for a, ligne in recus.items()}


def _verifier_lots(fournisseur, db, campagne, adresses, proposer, version_profils, rattachements=()):
    if not adresses:
        return {}

    def soumettre(lot, membres):
        controles = _controler(fournisseur, db, lot, sorted(set(membres.values())))
        return {ref: controles[adresse] for ref, adresse in membres.items()}

    return lots.executer(db, campagne, "verification", 1, ACTEUR, proposer, LIMITE, soumettre,
                         version_profils=version_profils, lire_entree_run=getattr(fournisseur, "entree_run", None),
                         lire_historique=lambda cle, adresses: _controler(fournisseur, db, cle, adresses),
                         acteur_lecture=ACTEUR, rattachements=rattachements)


def verifier_entreprises(fournisseur, db, campagne, selection, *, version_profils=None, rattachements=()):
    """La sélection associe la référence stable du membre à sa seule adresse proposée."""
    normalisees = {ref: adresse.strip().casefold() for ref, adresse in selection.items() if adresse}
    return _verifier_lots(fournisseur, db, campagne, set(normalisees.values()),
                          lambda db: normalisees, version_profils, rattachements)


def verifier(fournisseur, base, cle, selection, *, version_profils=None):
    """Une entrée Kerix par adresse exige un rattachement univoque dans la campagne."""
    adresses = {a.strip().casefold() for a in selection if a.strip()}
    if base is not None:
        initialiser(base)
    if base is None or not est_campagne_kerix(base, cle):
        return verifier_historique(fournisseur, base, cle, adresses)

    membres = {}

    def proposer(db):
        version = version_profils_campagne(db, cle)
        decisions = decisions_rattachees(db, cle, version)
        references = references_par_adresse(db, cle, candidats_archives(db, version), decisions)
        membres.clear()
        for adresse in sorted(adresses):
            if references[adresse].univoque:
                ref, = references[adresse].entreprises
                membres.setdefault(ref, adresse)
        return membres

    controles = _verifier_lots(fournisseur, base, cle, adresses, proposer, version_profils)
    return {membres[ref]: controle for ref, controle in controles.items()}


def verifier_historique(fournisseur, base, cle, selection):
    adresses = sorted(set(selection))
    if base is not None:
        initialiser(base)
    resultats = {}
    for debut in range(0, len(adresses), LIMITE):
        fragment = adresses[debut:debut + LIMITE]
        identifiant = lots.cle_historique(cle, fragment)
        if base is not None:
            _consigner_fragment_historique(base, cle, identifiant, fragment)
        resultats.update(_controler(fournisseur, base, identifiant, fragment))
    return resultats


def _consigner_fragment_historique(base, campagne, cle, adresses):
    if not base.in_transaction:
        with transaction_immediate(base):
            lots.consigner_adresses(base, campagne, cle, adresses)
        return

    # Seule la relecture peut partager la transaction de l'appelant.
    if base.execute("SELECT 1 FROM runs WHERE cle=? AND run IS NOT NULL", (cle,)).fetchone() is None:
        raise ValueError("Un nouveau run exige une réservation validée avant son démarrage")
    base.execute("SAVEPOINT relecture_verification")
    try:
        lots.consigner_adresses(base, campagne, cle, adresses)
    except BaseException:
        base.execute("ROLLBACK TO relecture_verification")
        raise
    finally:
        base.execute("RELEASE relecture_verification")
