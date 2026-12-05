"""Journaliser la qualification et transmettre au CRM les admissions confirmées."""
import json
import hashlib

from .verification import qualifier_profil_kerix, verifier_historique, verifier_entreprises
from .codex import qualifier_codex
from .couverture.journal import (boite_de_service, candidats_archives, decisions_rattachees, est_campagne_kerix,
                                 initialiser, profil_admission, references_par_adresse, transaction_immediate,
                                 version_profils_campagne)


def _references_candidats(base, campagne, version, rattachements):
    preuves = rattachements.union(candidats_archives(base, version))
    return references_par_adresse(base, campagne, preuves, decisions_rattachees(base, campagne, version))


def _controler_profils(base, campagne, decisions, fournisseur, kerix, version_profils, rattachements):
    qualifies = {url: d["email"].strip().casefold() for url, d in decisions.items()
                 if d["verdict"] == "correspond"}
    if not kerix:
        controles = verifier_historique(fournisseur, base, campagne, qualifies.values())
        return {url: controles[adresse] for url, adresse in qualifies.items()}

    # Une admission en attente de Twenty désigne déjà son destinataire.
    retenus = {}
    version = version_profils or version_profils_campagne(base, campagne)
    controles_acquis = {}
    for ref, adresse, controle, url, crm in decisions_rattachees(base, campagne, version, admises=True):
        if crm is None and qualifies.get(url) == adresse.strip().casefold() and decisions[url]["entreprise"] == ref:
            retenus[ref] = url
            controles_acquis[url] = controle
    # Un lot peut être appliqué alors que sa décision reste à journaliser.
    adresses_acquises = set(base.execute("""SELECT entreprise, adresse FROM entrees_lots_kerix e
        JOIN lots_kerix l ON l.id=e.lot WHERE campagne=? AND famille='verification'
        AND etat='applique' AND json_extract(resultat,'$.verdict')='accepte'""", (campagne,)))
    refs = _references_candidats(base, campagne, version, rattachements)
    for (adresse,) in base.execute("""SELECT adresse FROM entrees_verification_historique
            WHERE campagne=? AND json_extract(resultat,'$.verdict')='accepte'""", (campagne,)):
        adresses_acquises.update((ref, adresse) for ref in refs[adresse].entreprises)
    for url, adresse in qualifies.items():
        ref = decisions[url]["entreprise"]
        if refs[adresse].univoque and (ref, adresse) in adresses_acquises:
            retenus.setdefault(ref, url)
    for url, adresse in qualifies.items():
        ref = decisions[url]["entreprise"]
        if refs[adresse].univoque:
            retenus.setdefault(ref, url)
    selection = {ref: qualifies[url] for ref, url in retenus.items() if url not in controles_acquis}
    controles = verifier_entreprises(fournisseur, base, campagne, selection, version_profils=version_profils,
                                     rattachements=rattachements)
    controles_acquis.update((retenus[ref], resultat) for ref, resultat in controles.items())
    return controles_acquis


def _empreinte_profil(profil):
    contenu = json.dumps(profil, ensure_ascii=False, sort_keys=True).encode()
    return hashlib.sha256(contenu).hexdigest()


def _concorde_avec_decision(base, version, identite, acquise, proposee):
    ref = acquise.get("entreprise")
    empreinte = acquise.get("profil_sha256")
    if ref is not None and ref != proposee["entreprise"]:
        return False
    if empreinte is not None and empreinte != proposee["profil_sha256"]:
        return False
    if ref and empreinte:
        return True
    archive = profil_admission(base, version, identite, acquise)
    return (archive is not None and archive.get("entreprise") == proposee["entreprise"]
            and _empreinte_profil(archive) == proposee["profil_sha256"])


def traiter_lot(base, campagne, profils, fournisseur, importer, qualification=qualifier_codex,
                *, kerix=False, version_profils=None):
    initialiser(base)
    kerix = kerix or est_campagne_kerix(base, campagne)
    rattachements = set()
    if kerix:
        profils = {url: profil for url, profil in profils.items() if isinstance(profil, dict)
                   and isinstance(profil.get("entreprise"), str) and profil["entreprise"].strip()}
        with transaction_immediate(base):
            version_profils = version_profils_campagne(base, campagne, version_profils)
        # Les preuves locales de tous les membres restent opposables, même si Codex est indisponible.
        for url, profil in profils.items():
            preuve = qualifier_profil_kerix(profil)
            if preuve["verdict"] == "correspond":
                rattachements.add((profil["entreprise"], preuve["email"], url))

        # Même une candidature non retenue peut contester le destinataire d'un verdict acquis.
        with transaction_immediate(base):
            base.executemany("""INSERT INTO rattachements_kerix(campagne,entreprise,adresse,identite)
                VALUES (?,?,?,?) ON CONFLICT(campagne,identite) DO UPDATE SET
                entreprise=excluded.entreprise, adresse=excluded.adresse""",
                ((campagne, ref, adresse, identite) for ref, adresse, identite in rattachements))
        acquises = {}
        controles = {}
        for url, q, v in base.execute("""SELECT identite, qualification, verification FROM decisions
                WHERE campagne=? AND json_extract(qualification,'$.verdict')='correspond'
                AND json_extract(verification,'$.verdict')='accepte'""", (campagne,)):
            if url not in profils:
                continue
            profil = profils[url]
            version = {"entreprise": profil["entreprise"], "profil_sha256": _empreinte_profil(profil)}
            decision = json.loads(q)
            if _concorde_avec_decision(base, version_profils, url, decision, version):
                acquises[url] = {**decision, **version}
                controles[url] = json.loads(v)
                rattachements.add((version["entreprise"], decision["email"].strip().casefold(), url))
        _appliquer_decisions(base, campagne, profils, importer, acquises, controles,
                             kerix, version_profils, rattachements)
        couvertes = {ref for ref, _, _, _, crm in decisions_rattachees(
            base, campagne, version_profils, admises=True) if crm is not None}
        profils = {url: p for url, p in profils.items() if url not in acquises and p["entreprise"] not in couvertes}

    decisions = {}
    for url, profil in profils.items():
        resultat = qualifier_profil_kerix(profil, qualification) if kerix else qualification(profil)
        decisions[url] = {**resultat, "profil_sha256": _empreinte_profil(profil)}
        if kerix:
            decisions[url]["entreprise"] = profil["entreprise"]
            if resultat["verdict"] == "correspond":
                rattachements.add((profil["entreprise"], resultat["email"].strip().casefold(), url))
    par_identite = _controler_profils(base, campagne, decisions, fournisseur, kerix, version_profils, rattachements)
    _appliquer_decisions(base, campagne, profils, importer, decisions, par_identite,
                         kerix, version_profils, rattachements)


def _appliquer_decisions(base, campagne, profils, importer, decisions, par_identite, kerix, version_profils,
                         rattachements):
    for url, decision in decisions.items():
        controle = par_identite.get(url)
        with transaction_immediate(base) if kerix else base:
            if kerix:
                # Le rejeu d’un verdict par adresse ne change pas le destinataire acquis.
                version = version_profils or version_profils_campagne(base, campagne)
                admissions = decisions_rattachees(base, campagne, version, admises=True)
                if any(ref == decision["entreprise"] and (identite != url or crm is not None)
                       for ref, _, _, identite, crm in admissions):
                    # La qualification du repli reste réutilisable lors du passage suivant.
                    controle = None
                if controle and controle["verdict"] == "accepte":
                    refs = _references_candidats(base, campagne, version, rattachements)
                    adresse = decision["email"].strip().casefold()
                    if boite_de_service(adresse) or not refs[adresse].univoque or refs[adresse].identites != {url}:
                        controle = None
            base.execute("""INSERT INTO decisions VALUES (?, ?, ?, ?, NULL)
                ON CONFLICT(campagne, identite) DO UPDATE SET
                qualification=excluded.qualification, verification=excluded.verification, twenty_id=NULL
                WHERE NOT ? OR (decisions.twenty_id IS NULL AND
                    json_extract(decisions.verification, '$.verdict') IS NULL)""",
                (campagne, url, json.dumps(decision), json.dumps(controle), kerix))
            if not controle or controle["verdict"] != "accepte":
                continue
            if kerix:
                # Un conflit peut avoir conservé une autre décision pour cette identité.
                enregistree = base.execute("""SELECT qualification, verification FROM decisions
                    WHERE campagne=? AND identite=? AND twenty_id IS NULL
                    AND json_extract(qualification, '$.verdict')='correspond'
                    AND json_extract(qualification, '$.email')=?
                    AND json_extract(verification, '$.verdict')='accepte'""",
                    (campagne, url, decision["email"])
                ).fetchone()
                if not enregistree:
                    continue
                acquise, controle = map(json.loads, enregistree)
                if not _concorde_avec_decision(base, version, url, acquise, decision):
                    continue
                decision = dict(acquise, entreprise=decision["entreprise"], profil_sha256=decision["profil_sha256"])
                version_import = hashlib.sha256(json.dumps(enregistree).encode()).hexdigest()
                cle = (campagne, url, version_import)
                # Une reprise d'incident repasse par le rapprochement de l'importeur Twenty.
                reserve = base.execute("""INSERT INTO imports_kerix VALUES (?,?,?,'reserve')
                    ON CONFLICT(campagne,identite) DO UPDATE SET etat='reserve'
                    WHERE imports_kerix.etat='incertain' AND imports_kerix.version=excluded.version""",
                    cle).rowcount
        if not kerix:
            identifiant = importer(url, profils[url], decision, controle)
            with base:
                base.execute("UPDATE decisions SET twenty_id=? WHERE campagne=? AND identite=?",
                             (identifiant, campagne, url))
            continue
        if reserve:
            try:
                identifiant = importer(url, profils[url], decision, controle)
            except Exception:
                with transaction_immediate(base):
                    base.execute("""UPDATE imports_kerix SET etat='incertain'
                        WHERE campagne=? AND identite=? AND version=?""", cle)
                raise
        else:
            # Une autre connexion peut écrire, ou son processus avoir perdu le reçu.
            # Une lecture seule peut alors terminer le lien local.
            retrouver = getattr(type(importer), "retrouver", None)
            if not retrouver:
                continue
            identifiant = importer.retrouver(url, profils[url], decision)
            if not identifiant:
                continue
        with transaction_immediate(base):
            base.execute("""UPDATE decisions SET twenty_id=? WHERE campagne=? AND identite=?
                AND qualification=? AND verification=? AND twenty_id IS NULL""",
                (identifiant, campagne, url, *enregistree))
            base.execute("DELETE FROM imports_kerix WHERE campagne=? AND identite=? AND version=?", cle)


def main():
    import argparse
    import os
    import sqlite3
    from pathlib import Path
    from urllib.parse import urlencode
    from urllib.request import Request, urlopen
    from .collecte import Apify
    from .twenty import ImportTwenty

    parser = argparse.ArgumentParser(description="Qualifier et admettre les profils collectés")
    parser.add_argument("campagne", type=Path)
    parser.add_argument("base")
    args = parser.parse_args()
    campagne = json.loads(args.campagne.read_text())
    version = hashlib.sha256(json.dumps(campagne, sort_keys=True).encode()).hexdigest()

    def api(methode, chemin, params=None, json=None):
        from json import dumps, load
        url = os.environ["TWENTY_BASE_URL"].rstrip("/") + "/rest/" + chemin
        if params:
            url += "?" + urlencode(params)
        req = Request(url, method=methode, data=dumps(json).encode() if json else None,
                      headers={"Authorization": "Bearer " + os.environ["TWENTY_API_KEY"],
                               "Content-Type": "application/json"})
        with urlopen(req, timeout=30) as reponse:
            return load(reponse)

    with sqlite3.connect(args.base) as base:
        lignes = base.execute("SELECT url, contenu FROM profils WHERE campagne=? ORDER BY rowid", (version,))
        profils = {url: json.loads(contenu) for url, contenu in lignes}
        traiter_lot(base, campagne["identifiant"], profils, Apify(os.environ["APIFY_TOKEN"]), ImportTwenty(api),
                    kerix=campagne.get("mode") == "kerix", version_profils=version)
        print(f"{len(profils)} profils traités")


if __name__ == "__main__":
    main()
