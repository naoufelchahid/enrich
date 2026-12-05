"""Réservation durable des passages payants par entreprise de campagne."""
import hashlib
import json
import re
from collections import defaultdict
from http.client import HTTPException
from itertools import islice
from typing import NamedTuple
from uuid import uuid4

from .journal import (boite_de_service, candidats_archives, decisions_rattachees, initialiser, references_par_adresse,
                      transaction_immediate, version_profils_campagne)


PLAFONDS = {"serp": 1, "recherche": 3, "verification": 2}


def _relire_verdict(ref, adresse, controle, numero, famille, passage, selection, lien, exclus, acquis,
                    relectures, crm=None):
    verdict = controle.get("verdict")
    positif = verdict == "accepte" and not boite_de_service(adresse)
    if positif and (crm or lien.univoque):
        exclus.add(ref)
    if famille == "verification" and selection[ref] == adresse and lien.univoque:
        relectures.setdefault(ref, controle)
        if numero == passage or verdict == "rejete" or positif:
            exclus.add(ref)
            if positif or ref not in acquis:
                acquis[ref] = controle


def _decisions(decisions, famille, passage, selection, refs, relectures):
    """Réutiliser uniquement les décisions rattachées à une entreprise identifiée."""
    exclus = set()
    acquis = {}
    for ref, adresse, controle, _, crm in decisions:
        if ref not in selection or controle is None:
            continue
        adresse = adresse.strip().casefold()
        # Les décisions historiques proviennent du premier passage.
        if famille == "verification" and passage == 1:
            exclus.add(ref)
        _relire_verdict(ref, adresse, controle, 1, famille, passage, selection,
                        refs[adresse], exclus, acquis, relectures, crm)
    return exclus, acquis


def cle_historique(campagne, adresses):
    return campagne + ":" + hashlib.sha256("\n".join(adresses).encode()).hexdigest()


def consigner_adresses(db, campagne, cle, adresses):
    db.executemany("""INSERT OR IGNORE INTO entrees_verification_historique
        (campagne, cle, adresse) VALUES (?,?,?)""",
        ((campagne, cle, adresse.strip().casefold()) for adresse in adresses))


class _EntreeRunManquante(Exception):
    """Le hachage local nécessite la lecture de l'entrée originale du run."""


class EntreeRunHistoriqueNonRapprochee(ValueError):
    """L'entrée historique n'a pas pu être rapprochée de son empreinte."""

    def __init__(self, cle, run):
        super().__init__(f"Entrée du run historique {run} non rapprochée")
        self.cle = cle


def _indexer_runs(db, campagne, references, proposees):
    from ..verification import LIMITE
    prefixe = campagne + ":"
    anciens = db.execute("""SELECT cle, run FROM runs r
        WHERE substr(cle, 1, ?)=? AND run IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM entrees_verification_historique e WHERE e.campagne=? AND e.cle=r.cle)
        """, (len(prefixe), prefixe, campagne))
    anciens = [(cle, run) for cle, run in anciens if re.fullmatch("[0-9a-f]{64}", cle[len(prefixe):])]
    if not anciens:
        return
    groupes = {cle_historique(campagne, [a]): [a] for a in references}
    for adresses in (sorted(references), sorted(set(proposees))):
        for debut in range(0, len(adresses), LIMITE):
            fragment = adresses[debut:debut + LIMITE]
            groupes[cle_historique(campagne, fragment)] = fragment
    for cle, run in anciens:
        if cle not in groupes:
            raise _EntreeRunManquante(cle, run)
        consigner_adresses(db, campagne, cle, groupes[cle])


class _LectureRun(NamedTuple):
    cle: str
    adresses: list[str]
    membres: dict[str, str] | None = None


def _fragment_historique(db, campagne, references, selection, famille, passage, appliques,
                         deja_verifies, exclus, acquis, reprendre, echecs, verifications, relectures):
    """Relire les observations par adresse et recenser les runs payés par entreprise."""
    engagements = defaultdict(set)
    observations = defaultdict(dict)
    en_attente = set()
    adresses_par_run = defaultdict(list)
    lignes = db.execute("""SELECT h.cle, h.adresse, h.entreprise, r.run, h.resultat
        FROM entrees_verification_historique h LEFT JOIN runs r ON r.cle=h.cle
        WHERE h.campagne=? ORDER BY h.cle, h.adresse""", (campagne,)).fetchall()
    for cle, adresse, rattachement, run, resultat in lignes:
        adresses_par_run[cle].append(adresse)
        lien = references[adresse]
        if len(lien.entreprises) == 1 and rattachement is None:
            ref, = lien.entreprises
            db.execute("""UPDATE entrees_verification_historique SET entreprise=?
                WHERE campagne=? AND cle=? AND adresse=?""", (ref, campagne, cle, adresse))
        for ref in lien.entreprises:
            if ref not in selection:
                continue
            if famille == "verification":
                if run:
                    verifications[ref].add(("run", run))
                if passage == 1:
                    exclus.add(ref)
            if resultat is not None:
                controle = json.loads(resultat)
                deja_verifies.add((ref, adresse))
                observations[ref, adresse].setdefault(controle.get("verdict"), controle)
            # Seule une application rattachée à ce run peut lever l'engagement.
            elif (not run or (reprendre and selection[ref] == adresse and lien.univoque)
                  or (ref, adresse, run) not in appliques):
                exclus.add(ref)
                source = (adresse, cle) if run and lien.univoque else None
                engagements[ref].add(source)
                en_attente.add((ref, adresse))

    for (ref, adresse), par_verdict in observations.items():
        if (ref, adresse) in en_attente:
            continue
        if "accepte" in par_verdict and "rejete" in par_verdict:
            controle = {"verdict": "rejete", "motif": "verdicts_contradictoires"}
        else:
            controle = par_verdict.get("accepte") or par_verdict.get("rejete") or next(iter(par_verdict.values()))
        _relire_verdict(ref, adresse, controle, 1, famille, passage, selection, references[adresse],
                        exclus, acquis, relectures)

    if reprendre:
        for ref, sources in engagements.items():
            if not references[selection[ref]].univoque:
                continue
            correspondantes = {source[1] for source in sources if source and source[0] == selection[ref]}
            if correspondantes:
                # Chaque run identifié a son propre verdict pour cette adresse.
                cle = min(correspondantes - echecs.keys(), default=None)
                if cle is not None:
                    return _LectureRun(cle, adresses_par_run[cle])
                continue
            if ref in acquis:
                continue
            cles = {source[1] for source in sources if source}
            if len(cles) == 1 and None not in sources:
                cle, = cles
                if cle not in echecs:
                    return _LectureRun(cle, adresses_par_run[cle])


def _choisir(db, campagne, famille, passage, acteur, proposer, limite, echecs, version_profils, rattachements,
             peut_relire):
    """Sous BEGIN IMMEDIATE, retrouver un run à lire ou réserver un seul fragment."""
    selection = {ref: valeur for ref, valeur in proposer(db).items() if ref and valeur}
    if not selection:
        return {}, None

    ambigus = set()
    decisions = list(decisions_rattachees(db, campagne, version_profils))
    archives = candidats_archives(db, version_profils)
    refs = references_par_adresse(db, campagne, archives, decisions)
    if famille == "verification":
        selection = {ref: adresse.strip().casefold() for ref, adresse in selection.items()
                     if isinstance(adresse, str) and adresse.strip() and not boite_de_service(adresse)}
        for ref, adresse, identite in rattachements:
            refs[adresse].ajouter(ref, identite)
        for ref, adresse in selection.items():
            refs[adresse].ajouter(ref)
        ambigus = {ref for ref, adresse in selection.items() if not refs[adresse].univoque}
    _indexer_runs(db, campagne, refs, selection.values() if famille == "verification" else ())
    relectures = {}
    exclus, acquis = _decisions(decisions, famille, passage, selection, refs, relectures)
    exclus.update(ambigus)
    deja_verifies = {(ref, adresse.strip().casefold()) for ref, adresse, controle, _, _ in decisions
                      if controle is not None}
    from ..verification import ACTEUR
    lecture_native = False
    appliques = set()
    verifications = defaultdict(set)
    reprise = None
    for ref, besoin, numero, fournisseur, valeur, etat, resultat, lot, run in db.execute("""
        SELECT e.entreprise, e.famille, e.passage, l.acteur, e.valeur, l.etat,
               e.resultat, l.id, r.run
        FROM entrees_lots_kerix e JOIN lots_kerix l ON e.lot=l.id
        LEFT JOIN runs r ON r.cle=l.id WHERE e.campagne=?""", (campagne,)):
        if ref not in selection:
            continue
        meme_passage = (besoin, numero) == (famille, passage)
        if meme_passage or etat != "applique":
            exclus.add(ref)
        controle = json.loads(resultat) if resultat is not None else None
        if besoin == "verification":
            if famille == "verification" and (run or etat == "applique"):
                verifications[ref].add(("run", run) if run else ("lot", lot))
            if etat == "applique":
                deja_verifies.add((ref, valeur))
                appliques.add((ref, valeur, run))
                if controle:
                    _relire_verdict(ref, valeur, controle, numero, famille, passage, selection,
                                    refs[valeur], exclus, acquis, relectures)
        if etat != "applique" and run and lot not in echecs and ref not in ambigus:
            if meme_passage and (acteur == fournisseur or famille == "serp"):
                reprise, lecture_native = lot, False
            elif famille == besoin == "verification" and peut_relire(fournisseur):
                reprise, lecture_native = lot, True
        elif (etat == "applique" and besoin != "verification" and meme_passage
              and acteur == fournisseur and valeur == selection[ref]):
            acquis[ref] = controle

    lecture = _fragment_historique(db, campagne, refs, selection, famille, passage, appliques,
                                   deja_verifies, exclus, acquis, famille == "verification" and peut_relire(ACTEUR),
                                   echecs, verifications, relectures)
    if reprise:
        membres = dict(db.execute(
            "SELECT entreprise, valeur FROM entrees_lots_kerix WHERE lot=? ORDER BY rowid", (reprise,)))
        if lecture_native:
            return acquis, _LectureRun(reprise, list(membres.values()), membres)
        return acquis, (reprise, membres)

    if lecture:
        return acquis, lecture

    if famille == "verification":
        for ref, runs in verifications.items():
            if len(runs) >= PLAFONDS[famille]:
                exclus.add(ref)
                if ref in relectures:
                    acquis.setdefault(ref, relectures[ref])
    elif famille == "recherche":
        candidats = {(ref, adresse) for ref, adresse, _ in candidats_archives(db, version_profils, nominatifs=True)}
        candidats.update((ref, adresse.strip().casefold()) for ref, adresse, controle, _, _ in decisions
                         if controle is None)
        exclus.update(ref for ref, adresse in candidats - deja_verifies if refs[adresse].univoque
                     and not boite_de_service(adresse))
    libres = {ref: valeur for ref, valeur in selection.items() if ref not in exclus}
    membres = dict(islice(libres.items(), limite))
    if not membres:
        return acquis, None
    lot = "kerix:" + uuid4().hex
    db.execute("INSERT INTO lots_kerix VALUES (?, ?, 'reserve')", (lot, acteur))
    db.executemany("""INSERT INTO entrees_lots_kerix
        (lot, campagne, entreprise, famille, passage, valeur, adresse, identite) VALUES (?,?,?,?,?,?,?,?)""",
        ((lot, campagne, ref, famille, passage, valeur, valeur if famille == "verification" else None,
          next(iter(refs[valeur].identites), None) if famille == "verification" else None)
         for ref, valeur in membres.items()))
    return acquis, (lot, membres)


def executer(db, campagne, famille, passage, acteur, proposer, limite, soumettre, *,
             version_profils=None, lire_entree_run=None, lire_historique=None, acteur_lecture=None, rattachements=(),
             preparer=None, reconcilier_resultats=None):
    """Traiter un besoin homogène, aux limites de l'acteur.

    proposer(db) relit les entrées par référence d'entreprise dans la transaction.
    La connexion doit être disponible pour valider chaque réservation avant le POST.
    soumettre(lot, membres) utilise le lot comme clé du run et rend un résultat
    par membre. preparer(lot, membres) consigne l'entrée dans la transaction de
    réservation, avant sa validation. lire_historique(cle, adresses) normalise le dataset déjà payé.
    reconcilier_resultats(db, lot, resultats) intervient dans la transaction si le lot est déjà appliqué.
    acteur_lecture précise son acteur si le lecteur est spécialisé. Une exception conserve la réservation, y compris après un POST
    sans réponse. Seul un run identifié peut être relu.
    """
    if type(passage) is not int or not 1 <= passage <= PLAFONDS.get(famille, 0):
        raise ValueError("Famille ou numéro de passage hors plafond")
    if type(limite) is not int or limite < 1:
        raise ValueError("Limite de l’acteur invalide")
    initialiser(db)
    def peut_relire(fournisseur):
        return lire_historique is not None and (acteur_lecture is None or fournisseur == acteur_lecture)

    echecs = {}
    while True:
        try:
            with transaction_immediate(db):
                version = version_profils_campagne(db, campagne, version_profils)
                acquis, fragment = _choisir(db, campagne, famille, passage, acteur, proposer, limite, echecs,
                                           version, rattachements, peut_relire)
                if preparer and fragment and not isinstance(fragment, _LectureRun):
                    if not db.execute("SELECT 1 FROM runs WHERE cle=?", (fragment[0],)).fetchone():
                        preparer(*fragment)
        except _EntreeRunManquante as demande:
            cle, run = demande.args
            entree = lire_entree_run(run) if lire_entree_run else None
            adresses = entree.get("emails") if isinstance(entree, dict) else None
            if (not isinstance(adresses, list) or not adresses or not all(isinstance(a, str) for a in adresses)
                    or cle_historique(campagne, sorted(adresses)) != cle):
                raise EntreeRunHistoriqueNonRapprochee(cle, run) from demande
            with transaction_immediate(db):
                consigner_adresses(db, campagne, cle, adresses)
            continue
        if fragment is None:
            if echecs and not acquis:
                raise next(iter(echecs.values()))
            return acquis
        lot = fragment[0]
        absent = {"verdict": "attente_technique", "motif": "ligne_absente"}
        try:
            if isinstance(fragment, _LectureRun):
                observations = lire_historique(lot, fragment.adresses)
                membres = fragment.membres
                if membres is None:
                    with transaction_immediate(db):
                        db.executemany("""UPDATE entrees_verification_historique SET resultat=?
                            WHERE campagne=? AND cle=? AND adresse=? AND resultat IS NULL""",
                            ((json.dumps(observations.get(adresse, absent)), campagne, lot, adresse)
                             for adresse in fragment.adresses))
                    continue
                resultats = {ref: observations.get(adresse, absent) for ref, adresse in membres.items()}
            else:
                lot, membres = fragment
                resultats = soumettre(lot, membres)
        except (OSError, HTTPException, RuntimeError, json.JSONDecodeError, UnicodeDecodeError) as erreur:
            with transaction_immediate(db):
                db.execute("""UPDATE lots_kerix SET etat='incertain' WHERE id=? AND etat='reserve'
                    AND NOT EXISTS (SELECT 1 FROM runs WHERE cle=? AND run IS NOT NULL)""", (lot, lot))
            echecs[lot] = erreur
            continue
        with transaction_immediate(db):
            # Deux lecteurs du même run peuvent terminer en même temps.
            if db.execute("UPDATE lots_kerix SET etat='applique' WHERE id=? AND etat!='applique'",
                          (lot,)).rowcount:
                db.executemany("UPDATE entrees_lots_kerix SET resultat=? WHERE lot=? AND entreprise=?",
                               ((json.dumps(resultats.get(ref, absent)), lot, ref) for ref in membres))
            elif reconcilier_resultats:
                reconcilier_resultats(db, lot, resultats)
