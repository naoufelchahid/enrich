"""Résoudre les domaines de la population Kerix et relire ses lots SERP."""
import ipaddress
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from hashlib import sha256
from urllib.parse import urlencode, urlsplit

from ..collecte import Apify
from .agent_serp import AgentSerp, VERSION_CONTRAT, VERSION_INSTRUCTIONS
from .journal import initialiser, transaction_immediate
from .kerix import lire_instantane
from .lots import EntreeRunHistoriqueNonRapprochee, executer


ACTEUR = "apify~google-search-scraper"
CHAMPS = ("nom", "ville", "activite")
CHAMPS_PREUVE = ("url", "titre", "extrait")
FENETRE = timedelta(seconds=90)
ERREURS_FOURNISSEUR = (OSError, HTTPException, RuntimeError, KeyError, ValueError, TypeError, AttributeError)
INTERMEDIAIRES = {"kerix.net", "kompass.com", "linkedin.com", "facebook.com", "instagram.com",
                  "google.com", "google.co.ma", "maps.app.goo.gl", "wa.me", "whatsapp.com",
                  "telecontact.ma", "pagesjaunes.fr", "youtube.com"}
# L'inventaire des hôtes est syntaxique. Le rôle juge leur attribution.
LIEN_DANS_PREUVE = re.compile(
    r"(?<![\w@./-])"
    r"(?:[a-z][a-z0-9+.-]*://[^\s,;|<>\"«»“”]+"
    r"|(?:[\w-]+\.)+[\w-]+(?:[/:?#][^\s,;|<>\"«»“”]+)?(?![\w@-]|\.[\w.-]))",
    re.IGNORECASE,
)
LABEL_DNS = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
ATTENTE_GROUPE = "preuves_serp_a_regrouper"
INCIDENTS_AGENT = {"decision_serp_invalide", "agent_serp_indisponible"}


class _IncidentSerp(RuntimeError):
    """Le lot conserve la réservation et peut être relu ou rapproché."""


def _mots(texte):
    lettres = unicodedata.normalize("NFKD", texte.casefold())
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in lettres if not unicodedata.combining(c))))


def _domaine(site):
    if not isinstance(site, str) or not site.strip() or any(c.isspace() for c in site.strip()):
        return None
    try:
        site = site.strip()
        url = urlsplit(site if "://" in site else f"https://{site}")
        if url.scheme not in {"http", "https"} or url.username is not None or url.password is not None:
            return None
        url.port  # Vérifie également la syntaxe du port éventuel.
        hote = (url.hostname or "").rstrip(".").removeprefix("www.")
        domaine = hote.encode("idna").decode("ascii")
    except (ValueError, UnicodeError):
        return None
    labels = domaine.split(".")
    if len(labels) < 2 or not all(LABEL_DNS.fullmatch(label) for label in labels):
        return None
    try:
        ipaddress.ip_address(domaine)
    except ValueError:
        return domaine
    return None


def _dossier(etat, etape, motif, action, *, domaine=None, source=None, preuve=None):
    return {"domaine": domaine, "source": source, "preuve": preuve, "etat_resolution": etat,
            "etape": etape, "motif": motif, "prochaine_action": action, "personne": None}


def _incident(motif, *, action="reprendre", preuve=None):
    return _dossier("incident", "serp", motif, action, preuve=preuve)


def _sous_hote_ou_identique(domaine, hote):
    return domaine == hote or domaine.endswith("." + hote)


def _est_intermediaire(domaine):
    return any(_sous_hote_ou_identique(domaine, hote) for hote in INTERMEDIAIRES)


def _domaine_kerix(site):
    domaine = _domaine(site)
    return domaine if domaine and not _est_intermediaire(domaine) else None


def _site_kerix(fiche):
    site = fiche.get("site")
    domaine = _domaine_kerix(site)
    if domaine:
        preuve = {"origine": "kerix", "fiche": fiche["fiche"], "site": site}
        return _dossier("confirme", "kerix", "site_indique_par_kerix", "rechercher_personne",
                        domaine=domaine, source=site, preuve=preuve)
    return _dossier("a_confirmer", "kerix", "site_manquant_ou_invalide", "resoudre_domaine")


def _ligne_organique(resultat):
    champs = resultat if isinstance(resultat, dict) else {}
    return {"url": champs.get("url"), "titre": champs.get("title"),
            "extrait": champs.get("description", ""), "brut": resultat}


def _json(valeur):
    texte = json.dumps(valeur, sort_keys=True, ensure_ascii=False, allow_nan=False)
    texte.encode("utf-8")
    return texte


def _preuves(lignes):
    sources = {}
    vues = set()
    for indice, ligne in enumerate(lignes, 1):
        if ligne.get("vide") is True:
            continue
        url, titre, extrait = champs = tuple(ligne.get(champ) for champ in CHAMPS_PREUVE)
        hote = _domaine(url)
        if not hote or not isinstance(titre, str) or not titre.strip() or not isinstance(extrait, str):
            raise ValueError("ligne_serp_inexploitable")
        if champs in vues:
            continue
        vues.add(champs)
        domaines = {hote}
        for texte in (titre, extrait):
            domaines.update(hote for lien in LIEN_DANS_PREUVE.findall(texte)
                            if (hote := _domaine(lien.rstrip(".!?)]"))))
        sources[f"S{indice}"] = {"url": url, "titre": titre, "extrait": extrait,
                                "domaines": sorted(hote for hote in domaines if not _est_intermediaire(hote))}
    return sources


def _valider(sortie, entree):
    if not isinstance(sortie, dict) or set(sortie) != {"decisions"} or not isinstance(sortie["decisions"], list):
        raise ValueError("Sortie SERP hors contrat")
    decisions = {}
    domaines_confirmes = set()
    domaines_kerix = {identite["domaine_kerix"] for identite in entree["autres"].values()
                     if identite["domaine_kerix"]}
    for decision in sortie["decisions"]:
        if not isinstance(decision, dict) or set(decision) != {
            "entreprise", "verdict", "domaine", "references", "justification",
        }:
            raise ValueError("Décision SERP hors contrat")
        ref, verdict, domaine = (decision[c] for c in ("entreprise", "verdict", "domaine"))
        refs, justification = decision["references"], decision["justification"]
        if not isinstance(ref, str) or ref not in entree["cibles"] or ref in decisions:
            raise ValueError("Cible SERP étrangère ou répétée")
        if (not isinstance(refs, list) or not refs
                or any(not isinstance(source, str) or source not in entree["preuves"] for source in refs)
                or len(set(refs)) != len(refs) or not isinstance(justification, str) or not justification.strip()):
            raise ValueError("Références ou justification SERP invalides")
        if verdict == "confirme":
            if not isinstance(domaine, str) or not any(
                domaine in entree["preuves"][source]["domaines"] for source in refs
            ):
                raise ValueError("Domaine SERP absent des références citées")
            if any(_sous_hote_ou_identique(domaine, autre) for autre in domaines_kerix):
                raise ValueError("Domaine SERP déjà attribué par Kerix à une autre fiche")
            if any(_sous_hote_ou_identique(domaine, autre) or _sous_hote_ou_identique(autre, domaine)
                   for autre in domaines_confirmes):
                raise ValueError("Plusieurs cibles confirmées pour un même site")
            domaines_confirmes.add(domaine)
        elif verdict not in ("ambigu", "preuves_insuffisantes") or domaine is not None:
            raise ValueError("Verdict SERP invalide")
        decisions[ref] = decision
    if decisions.keys() != entree["cibles"].keys():
        raise ValueError("Cibles SERP manquantes")
    return decisions


def _evaluer(base, campagne, lot, agent, entree, brutes):
    versions = {"modele": agent.modele, "version_instructions": VERSION_INSTRUCTIONS,
                "version_contrat": VERSION_CONTRAT}
    contenu_brut = [{champ: valeur for champ, valeur in ligne.items() if champ != "entreprise"}
                    for ligne in brutes]
    empreinte = sha256(_json({"entree": entree, "brutes": contenu_brut, "versions": versions}).encode()).hexdigest()
    trace = dict(versions, empreinte=empreinte, lot=lot, entree_agent=entree)
    cache = """SELECT lot, sortie FROM evaluations_serp WHERE campagne=? AND empreinte=? AND reference=1"""
    cle = (campagne, empreinte)
    acquis = base.execute(cache, cle).fetchone()
    if acquis:
        trace["lot"], texte_sortie = acquis
        return _valider(json.loads(texte_sortie), entree), trace, None

    incident, detail, texte_sortie = None, None, None
    try:
        sortie = agent.decider(json.loads(_json(entree)))
        texte_sortie = _json(sortie)
        _valider(sortie, entree)
    except (OSError, RuntimeError) as erreur:
        incident, detail = "agent_serp_indisponible", str(erreur)
    except (ValueError, TypeError, KeyError) as erreur:
        incident, detail = "decision_serp_invalide", str(erreur)

    with transaction_immediate(base):
        # Le premier jugement valide fait référence. Chaque appel garde sa propre trace.
        acquis = base.execute(cache, cle).fetchone()
        base.execute("""INSERT INTO evaluations_serp
            (campagne, lot, empreinte, entree, preuves_brutes, modele, version_instructions, version_contrat,
             sortie, incident, detail, reference) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (campagne, lot, empreinte, _json(entree), _json(brutes), agent.modele,
             VERSION_INSTRUCTIONS, VERSION_CONTRAT, texte_sortie, incident, detail,
             int(acquis is None and incident is None)))
    if acquis:
        trace["lot"], texte_sortie = acquis
        incident = None
    decisions = _valider(json.loads(texte_sortie), entree) if incident is None else None
    return decisions, trace, incident


def _lignes_exploitables(lignes):
    if not lignes:
        raise ValueError("ligne_serp_absente")
    if any("incident" in ligne for ligne in lignes):
        raise ValueError("incident_fournisseur_serp")
    _json(lignes)
    if lignes[0].get("terme_ambigu") is True:
        lignes = [_ligne_organique(resultat) for resultat in lignes[0]["brut"]["organicResults"]]
    return lignes


def _resultat(base, campagne, lot, ref, requete, brutes, identites, groupes, agent):
    preuve = {"origine": "serp", "entree": requete, "lignes": brutes}
    try:
        lignes = _lignes_exploitables(brutes)
        sources = _preuves(lignes)
    except (ValueError, TypeError) as erreur:
        motif = str(erreur)
        if motif in {"ligne_serp_inexploitable", "ligne_serp_absente", "incident_fournisseur_serp"}:
            return _incident(motif, preuve=preuve)
        return _incident("ligne_serp_inexploitable")
    if len(groupes[_terme(requete)]) > 1:
        return _incident(ATTENTE_GROUPE, preuve=preuve)
    if not sources:
        return _dossier("sans_domaine", "serp", "serp_sans_resultat", None, preuve=preuve)
    entree = _entree_agent([ref], identites, sources)
    decisions, trace, incident = _evaluer(base, campagne, lot, agent, entree, brutes)
    return _appliquer_decision(ref, preuve, lignes, sources, decisions, trace, incident)


def _entree_agent(groupe, identites, sources):
    return {"cibles": {cle: identites[cle] for cle in groupe},
            "autres": {cle: identite for cle, identite in identites.items() if cle not in groupe},
            "preuves": sources}


def _appliquer_decision(ref, preuve, lignes, sources, decisions, trace, incident):
    preuve.update(trace)
    if incident:
        return _incident(incident, preuve=preuve)
    decision = decisions[ref]
    preuve["decision"] = decision
    if decision["verdict"] != "confirme":
        motif = "entreprises_indissociables" if decision["verdict"] == "ambigu" else "preuves_insuffisantes"
        return _dossier("sans_domaine", "serp", motif, None, preuve=preuve)
    references = decision["references"]
    sources_citees = [lignes[int(cle[1:]) - 1] for cle in references]
    source_domaine = next(sources[cle]["url"] for cle in references if decision["domaine"] in sources[cle]["domaines"])
    preuve.update(concordance=preuve["entree"], sources=sources_citees)
    return _dossier("confirme", "serp", "concordance_nom_ville_activite", "rechercher_personne",
                    domaine=decision["domaine"], source=source_domaine, preuve=preuve)


def _publier_jugements_acquis(base, lot, resultats):
    # Un lecteur peut avoir publié son incident pendant l'évaluation du même dossier.
    # Seul un jugement acquis pour cette empreinte peut remplacer cet incident.
    base.executemany("""UPDATE entrees_lots_kerix SET resultat=?
        WHERE lot=? AND entreprise=? AND famille='serp'
          AND json_extract(resultat, '$.motif') IN (?, ?)
          AND json_extract(resultat, '$.preuve.empreinte')=?""",
        ((_json(dossier), lot, ref, *sorted(INCIDENTS_AGENT), preuve["empreinte"])
         for ref, dossier in resultats.items() if "decision" in (preuve := dossier.get("preuve") or {})))


def _requete(fiche):
    return {champ: fiche[champ] for champ in CHAMPS}


def _terme(requete):
    return " ".join(" ".join(requete[champ].split()) for champ in CHAMPS)


def _entree_apify(lot, requetes):
    termes = dict.fromkeys(_terme(r) for r in requetes.values())
    # Le fragment reste dans INPUT pour distinguer deux soumissions de contenu
    # identique. Il ne fait pas partie de la requête HTTP envoyée à Google.
    urls = [f"https://www.google.com/search?{urlencode({'q': terme, 'gl': 'ma'})}#{lot}" for terme in termes]
    return {"queries": "\n".join(urls), "maxPagesPerQuery": 1, "saveHtmlToKeyValueStore": False}


def _normaliser_apify(pages, requetes, termes_ambigus):
    par_terme = defaultdict(list)
    for ref, requete in requetes.items():
        par_terme[_terme(requete)].append(ref)
    compte = Counter()
    lignes = []
    for page in pages:
        if not isinstance(page, dict) or not isinstance(page.get("searchQuery"), dict):
            continue
        terme = page["searchQuery"].get("term")
        if not isinstance(terme, str) or terme not in par_terme:
            continue
        compte[terme] += 1
        refs = par_terme[terme]
        if compte[terme] != 1:
            lignes.extend({"entreprise": ref, "incident": "requete_serp_ambigue", "brut": page} for ref in refs)
            continue
        organiques = page.get("organicResults")
        if page.get("error") or page.get("errorMessage") or not isinstance(organiques, list):
            lignes.extend({"entreprise": ref, "incident": "page_serp_inexploitable", "brut": page} for ref in refs)
        elif not organiques:
            lignes.extend({"entreprise": ref, "vide": True, "brut": page} for ref in refs)
        elif terme in termes_ambigus:
            # La page partagée reste consultable pour chaque identité.
            lignes.extend({"entreprise": ref, "terme_ambigu": True, "brut": page} for ref in refs)
        else:
            for resultat in organiques:
                lignes.extend(dict(_ligne_organique(resultat), entreprise=ref) for ref in refs)
    return lignes


def _lire_resultats(fournisseur, run, requetes, termes_ambigus):
    if isinstance(fournisseur, Apify):
        lignes = _normaliser_apify(fournisseur.resultats(run, dataset=run["defaultDatasetId"]),
                                  requetes, termes_ambigus)
    else:
        lignes = fournisseur.lire_resultats(run)
    par_ref = defaultdict(list)
    for ligne in lignes:
        if isinstance(ligne, dict) and isinstance(ligne.get("entreprise"), str) and ligne["entreprise"] in requetes:
            par_ref[ligne["entreprise"]].append(ligne)
    return par_ref


def _references(run):
    if isinstance(run, dict):
        identifiant, dataset = run.get("id"), run.get("defaultDatasetId")
        if all(isinstance(valeur, str) and re.fullmatch(r"[A-Za-z0-9_-]+", valeur)
               for valeur in (identifiant, dataset)):
            return identifiant, dataset
    raise RuntimeError("Références de run ou de dataset Apify manquantes")


def _enregistrer_run(base, lot, run):
    identifiant, dataset = _references(run)
    with transaction_immediate(base):
        if base.execute("SELECT 1 FROM runs WHERE run=? AND cle!=?", (identifiant, lot)).fetchone():
            raise RuntimeError("Run Apify déjà associé à un autre lot")
        base.execute("INSERT INTO runs VALUES (?,?,?) ON CONFLICT(cle) DO NOTHING", (lot, identifiant, dataset))
        if base.execute("SELECT run, dataset FROM runs WHERE cle=?", (lot,)).fetchone() != (identifiant, dataset):
            raise RuntimeError("Références Apify concurrentes pour le même lot")


def _date(texte):
    date = datetime.fromisoformat(texte)
    if date.utcoffset() is None:
        raise ValueError("Date Apify sans fuseau horaire")
    return date


def _rapprocher(fournisseur, acteur, entree, requetes, debut, fin):
    if isinstance(fournisseur, Apify):
        candidats = fournisseur.runs(acteur, debut=debut.isoformat(), fin=fin.isoformat())
    else:
        candidats = fournisseur.rapprocher(acteur, requetes, debut=debut, fin=fin)
    matches = {}
    for candidat in candidats:
        if not isinstance(candidat, dict) or not candidat.get("startedAt"):
            continue
        date = _date(candidat["startedAt"])
        if not debut <= date <= fin:
            continue
        if isinstance(fournisseur, Apify):
            identifiant, _ = _references(candidat)
            correspond = fournisseur.entree_run(identifiant) == entree
        else:
            correspond = candidat.get("acteur") == acteur and candidat.get("input") == requetes
        if correspond:
            identifiant, dataset = _references(candidat)
            if identifiant in matches and matches[identifiant] != dataset:
                return None
            matches[identifiant] = dataset
    if len(matches) == 1:
        identifiant, dataset = next(iter(matches.items()))
        return {"id": identifiant, "defaultDatasetId": dataset}
    return None


def _relire_run(fournisseur, identifiant, dataset, recu=None):
    if isinstance(fournisseur, Apify):
        run = recu if recu is not None else fournisseur.run(identifiant)
        if _references(run) != (identifiant, dataset):
            raise RuntimeError("Run ou dataset Apify incohérent")
        return run
    return dict(recu or {}, id=identifiant, defaultDatasetId=dataset)


def _lots_serp(base, campagne):
    return base.execute("""SELECT l.id, l.acteur, l.etat, s.entree, s.debut, s.fin, r.run, r.dataset
        FROM lots_kerix l JOIN soumissions_serp s ON s.lot=l.id LEFT JOIN runs r ON r.cle=l.id
        WHERE EXISTS (SELECT 1 FROM entrees_lots_kerix e WHERE e.lot=l.id AND e.campagne=?)""",
        (campagne,)).fetchall()


def _requetes_persistees(base, lot):
    return {ref: json.loads(valeur) for ref, valeur in base.execute(
        "SELECT entreprise, valeur FROM entrees_lots_kerix WHERE lot=? ORDER BY entreprise", (lot,))}


def _reprendre(base, campagne, fournisseur, lire_resultats, evaluer, agent, termes_ambigus):
    for lot, acteur, etat, entree, debut, fin, run, dataset in _lots_serp(base, campagne):
        if run is None:
            requetes = _requetes_persistees(base, lot)
            try:
                recu = _rapprocher(fournisseur, acteur, json.loads(entree), requetes, _date(debut), _date(fin))
                if recu is not None:
                    _enregistrer_run(base, lot, recu)
            except ERREURS_FOURNISSEUR:
                continue
        elif etat == "applique":
            requetes = _requetes_persistees(base, lot)
            a_relire = {}
            evaluations = {}
            for ref, texte in base.execute(
                "SELECT entreprise, resultat FROM entrees_lots_kerix WHERE lot=? AND resultat IS NOT NULL", (lot,)
            ):
                dossier = json.loads(texte)
                preuve = dossier.get("preuve") or {}
                lignes = preuve.get("lignes")
                incident_agent = dossier.get("motif") in INCIDENTS_AGENT
                version_changee = "decision" in preuve and (
                    preuve["modele"], preuve["version_instructions"], preuve["version_contrat"]
                ) != (agent.modele, VERSION_INSTRUCTIONS, VERSION_CONTRAT)
                ancien = lignes and dossier.get("motif") in {
                    "concordance_nom_ville_activite", "domaines_concordants_multiples",
                    "entreprises_indissociables", "aucun_site_officiel_identifiable",
                } and "decision" not in preuve
                if _terme(requetes[ref]) in termes_ambigus:
                    if dossier["etat_resolution"] == "incident" and not incident_agent and dossier["motif"] != ATTENTE_GROUPE:
                        a_relire[ref] = texte
                elif lignes and (incident_agent or version_changee or ancien):
                    evaluations[ref] = (texte, lignes)
                elif dossier["etat_resolution"] == "incident":
                    a_relire[ref] = texte
            if a_relire:
                try:
                    lignes_relues = lire_resultats(_relire_run(fournisseur, run, dataset), requetes)
                except ERREURS_FOURNISSEUR:
                    lignes_relues = {}
                evaluations.update({ref: (texte, lignes_relues[ref]) for ref, texte in a_relire.items()
                                    if lignes_relues.get(ref)})
            if evaluations:
                resultats = evaluer(lot, {ref: requetes[ref] for ref in evaluations},
                                    {ref: lignes for ref, (_, lignes) in evaluations.items()})
                with transaction_immediate(base):
                    base.executemany("""UPDATE entrees_lots_kerix SET resultat=?
                        WHERE lot=? AND entreprise=? AND resultat=?""",
                        ((_json(resultats[ref]), lot, ref, texte) for ref, (texte, _) in evaluations.items()))
                    _publier_jugements_acquis(base, lot, resultats)


def _juger_groupe(base, campagne, observations, identites, agent):
    preuves, fragments, lignes_uniques = {}, [], {}
    for ref, (lot, texte) in observations.items():
        if texte is None:
            continue
        dossier = json.loads(texte)
        if dossier["etat_resolution"] == "incident" and dossier["motif"] not in INCIDENTS_AGENT | {ATTENTE_GROUPE}:
            continue
        preuve = dossier.get("preuve") or {}
        brutes = preuve.get("lignes", [])
        try:
            lignes = _lignes_exploitables(brutes)
            _preuves(lignes)
        except (ValueError, TypeError):
            continue
        preuves[ref] = {champ: preuve[champ] for champ in ("origine", "entree", "lignes")}
        fragments.append({"lot": lot, "membre": ref, "lignes": brutes})
        for ligne in lignes:
            if ligne.get("vide") is not True:
                cle = tuple(ligne.get(champ) for champ in CHAMPS_PREUVE)
                lignes_uniques.setdefault(cle, ligne)

    if preuves.keys() != observations.keys():
        return {ref: _incident(ATTENTE_GROUPE, preuve=preuve) for ref, preuve in preuves.items()}
    lignes = list(lignes_uniques.values())
    sources = _preuves(lignes)
    if not sources:
        return {ref: _dossier("sans_domaine", "serp", "serp_sans_resultat", None, preuve=preuve)
                for ref, preuve in preuves.items()}
    entree = _entree_agent(preuves, identites, sources)
    decisions, trace, incident = _evaluer(base, campagne, fragments[0]["lot"], agent, entree, fragments)
    return {ref: _appliquer_decision(ref, preuve, lignes, sources, decisions, trace, incident)
            for ref, preuve in preuves.items()}


def _finaliser_groupes(base, campagne, groupes, identites, agent):
    selection = """SELECT lot, resultat FROM entrees_lots_kerix
        WHERE campagne=? AND famille='serp' AND entreprise=?"""
    for groupe in groupes:
        def relire():
            return {ref: observation for ref in sorted(groupe)
                    if (observation := base.execute(selection, (campagne, ref)).fetchone()) is not None}

        # Le modèle est appelé hors transaction. Publier tous les verdicts ensemble
        # seulement si aucun lecteur concurrent n'a modifié les observations.
        with transaction_immediate(base):
            observations = relire()
        while True:
            resultats = _juger_groupe(base, campagne, observations, identites, agent)
            changements = {ref: texte for ref, resultat in resultats.items()
                           if (texte := _json(resultat)) != observations[ref][1]}
            if not changements:
                break
            with transaction_immediate(base):
                courant = relire()
                if courant == observations:
                    base.executemany("UPDATE entrees_lots_kerix SET resultat=? WHERE lot=? AND entreprise=?",
                                     ((texte, observations[ref][0], ref) for ref, texte in changements.items()))
                    break
            observations = courant


def lire_dossiers(base, campagne, fiches):
    """Projeter les sites Kerix et les résultats SERP persistés sans appel fournisseur."""
    dossiers = {fiche["id"]: _site_kerix(fiche) for fiche in fiches}
    for ref, resultat, run in base.execute("""SELECT e.entreprise, e.resultat, r.run
        FROM entrees_lots_kerix e LEFT JOIN runs r ON e.lot=r.cle
        WHERE e.campagne=? AND e.famille='serp'""", (campagne,)):
        if ref not in dossiers or dossiers[ref]["domaine"]:
            continue
        if resultat is not None:
            dossiers[ref] = json.loads(resultat)
        elif run:
            dossiers[ref] = _incident("dataset_serp_a_relire")
        else:
            dossiers[ref] = _incident("soumission_serp_a_rapprocher", action="rapprocher")
    for ref, in base.execute("""SELECT i.entreprise FROM incidents_serp_historiques i
        WHERE i.campagne=? AND NOT EXISTS (
            SELECT 1 FROM entrees_verification_historique e WHERE e.campagne=i.campagne AND e.cle=i.cle_run)
        AND NOT EXISTS (SELECT 1 FROM entrees_lots_kerix e
            WHERE e.campagne=i.campagne AND e.entreprise=i.entreprise AND e.famille='serp')""", (campagne,)):
        if ref in dossiers and dossiers[ref]["etat_resolution"] == "a_confirmer":
            dossiers[ref] = _incident("entree_run_historique_indisponible")
    return dossiers


def _enregistrer_incident_historique(base, campagne, cle_run, dossiers, references):
    base.executemany("""INSERT INTO incidents_serp_historiques
        SELECT ?, ?, ? WHERE NOT EXISTS (
            SELECT 1 FROM entrees_verification_historique WHERE campagne=? AND cle=?)
        ON CONFLICT(campagne, entreprise) DO UPDATE SET cle_run=excluded.cle_run""",
        ((campagne, ref, cle_run, campagne, cle_run) for ref in references
         if dossiers[ref]["etat_resolution"] == "a_confirmer"
         or dossiers[ref]["motif"] == "entree_run_historique_indisponible"))


def resoudre(base, campagne, fiches, fournisseur, *, acteur=ACTEUR, horloge=None, limite=None, agent=None):
    """Résoudre les fiches figées par référence, avec réservation et reprise SQLite."""
    initialiser(base)
    identifiant = campagne["identifiant"]
    instantane = lire_instantane(base, identifiant)
    if instantane is not None:
        fiches = instantane["fiches"]
    elif base.execute("SELECT 1 FROM pagination_kerix WHERE campagne=?", (identifiant,)).fetchone():
        raise ValueError("La population Kerix doit être figée avant la résolution des domaines")
    else:
        fiches = list(fiches)
    if not fiches:
        return {}
    agent = AgentSerp() if agent is None else agent
    # Le groupe est construit sur l'instantané entier, même en reprise d'un fragment.
    identites = {fiche["id"]: dict(_requete(fiche), domaine_kerix=_domaine_kerix(fiche.get("site")))
                 for fiche in fiches}
    groupes = defaultdict(list)
    for ref, identite in identites.items():
        if not identite["domaine_kerix"] and all(_mots(identite[champ]) for champ in CHAMPS):
            groupes[_terme(identite)].append(ref)
    termes_ambigus = {terme for terme, refs in groupes.items() if len(refs) > 1}
    heure = horloge if horloge is not None else lambda: datetime.now(timezone.utc)

    def lire_resultats(run, requetes):
        return _lire_resultats(fournisseur, run, requetes, termes_ambigus)

    def evaluer(lot, requetes, lignes):
        return {ref: _resultat(base, identifiant, lot, ref, requete, lignes.get(ref, []), identites, groupes, agent)
                for ref, requete in requetes.items()}

    def requetes_a_traiter(dossiers):
        return {f["id"]: json.dumps(_requete(f), sort_keys=True) for f in sorted(fiches, key=lambda f: f["id"])
                if dossiers[f["id"]]["etat_resolution"] in {"a_confirmer", "incident"}
                and all(_mots(f[c]) for c in CHAMPS)}

    def proposer(db):
        return requetes_a_traiter(lire_dossiers(db, identifiant, fiches))

    def lire_entree_historique(run):
        try:
            return fournisseur.entree_run(run)
        except ERREURS_FOURNISSEUR:
            return None

    def preparer(lot, membres):
        requetes = {ref: json.loads(valeur) for ref, valeur in membres.items()}
        entree = _entree_apify(lot, requetes) if isinstance(fournisseur, Apify) else requetes
        debut = _date(heure().isoformat()).astimezone(timezone.utc)
        base.execute("INSERT INTO soumissions_serp VALUES (?,?,?,?)",
                     (lot, json.dumps(entree, sort_keys=True), debut.isoformat(), (debut + FENETRE).isoformat()))

    def traiter(lot, membres):
        requetes = {ref: json.loads(valeur) for ref, valeur in membres.items()}
        connu = base.execute("SELECT run, dataset FROM runs WHERE cle=?", (lot,)).fetchone()
        recu = None
        try:
            if connu is None:
                entree, = base.execute("SELECT entree FROM soumissions_serp WHERE lot=?", (lot,)).fetchone()
                if isinstance(fournisseur, Apify):
                    recu = fournisseur.demarrer(acteur, json.loads(entree))
                else:
                    recu = fournisseur.soumettre(acteur, requetes)
                connu = _references(recu)
                _enregistrer_run(base, lot, recu)
            lignes = lire_resultats(_relire_run(fournisseur, *connu, recu=recu), requetes)
            return evaluer(lot, requetes, lignes)
        except ERREURS_FOURNISSEUR as erreur:
            raise _IncidentSerp(f"Lecture ou soumission du lot SERP {lot} interrompue") from erreur

    _reprendre(base, identifiant, fournisseur, lire_resultats, evaluer, agent, termes_ambigus)
    try:
        executer(base, identifiant, "serp", 1, acteur, proposer,
                 len(fiches) if limite is None else limite, traiter, preparer=preparer,
                 reconcilier_resultats=_publier_jugements_acquis,
                 lire_entree_run=lire_entree_historique if isinstance(fournisseur, Apify) else None)
    except EntreeRunHistoriqueNonRapprochee as incident:
        with transaction_immediate(base):
            dossiers = lire_dossiers(base, identifiant, fiches)
            _enregistrer_incident_historique(base, identifiant, incident.cle, dossiers, requetes_a_traiter(dossiers))
    except _IncidentSerp:
        pass
    _finaliser_groupes(base, identifiant, (groupes[terme] for terme in sorted(termes_ambigus)), identites, agent)
    return lire_dossiers(base, identifiant, fiches)
