"""Confrontation sans effet, puis écriture conditionnelle après arbitrage."""

import json
import re
from dataclasses import asdict, dataclass
from datetime import date

from .collecte import Correction
from .journal import Conflit, Reference, courant, encoder

ENTREPRISE = {"site_web", "ville", "activite_principale", "telephone", "email_standard"}
PERSONNE = {"fonction_actuelle", "profil_linkedin", "email_nominatif"}


@dataclass(frozen=True)
class Attestation:
    """Pièce du connecteur identifié, jamais une simple affirmation du rôle."""

    origine: str
    url: str
    date: str
    entreprise: str
    personne: str | None
    champ: str
    valeur: str
    identite: bool
    rattachement: bool
    professionnelle: bool = True


@dataclass
class Plan:
    ref: Reference
    admis: list
    refus: list
    doute: bool


def recevable(a, c, p, jour):
    if (
        not a
        or not a.identite
        or a.entreprise != p["entreprise"]
        or (a.champ, a.valeur) != (c.champ, c.apres)
    ):
        return False
    if (
        not a.url.startswith(("http://", "https://"))
        or not 0 <= (date.fromisoformat(jour) - date.fromisoformat(a.date)).days <= 30
    ):
        return False
    if c.fiche == "entreprise":
        return a.origine == "officiel" and c.champ in ENTREPRISE
    if (
        c.champ not in PERSONNE
        or a.personne != p["personne"]
        or not a.rattachement
        or a.origine not in ("officiel", "linkedin")
    ):
        return False
    if c.champ == "email_nominatif":
        return bool(
            c.avant
            and a.professionnelle
            and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", c.apres)
            and c.apres.split("@")[0].casefold()
            not in ("contact", "info", "support", "admin", "accueil")
        )
    if c.champ == "profil_linkedin":
        return "/in/" in c.apres and (a.origine != "linkedin" or a.url == c.apres)
    return True


def consolider(j, ref, persona_ref, propositions, preuves, jour, *, contradictions=()):
    if ref != persona_ref:
        raise Conflit("Branches incompatibles")
    with j.store.transaction() as db:
        p = courant(db, ref)
    plan = Plan(
        ref,
        [],
        [],
        bool(set(contradictions) & {"identite", "email_nominatif", "email_standard"}),
    )
    groupes = {}
    for brut in propositions:
        c = Correction.model_validate(brut)
        a = preuves.get(c.preuve)
        if c.apres == c.avant or not recevable(a, c, p, jour):
            plan.refus.append(
                dict(
                    **brut,
                    rejet="Preuve insuffisante ou valeur inchangée",
                    accuse=False,
                )
            )
            continue
        groupes.setdefault(c.champ, []).append((brut, asdict(a)))
    for champ, g in groupes.items():
        if champ in contradictions or len({(c["avant"], c["apres"]) for c, a in g}) > 1:
            plan.doute |= champ in ("email_nominatif", "email_standard")
            plan.refus.extend(
                dict(**c, rejet="Contradiction", accuse=False) for c, a in g
            )
        else:
            plan.admis.append(
                dict(**g[0][0], sources=[a for c, a in g], verification=jour)
            )
    return plan


def appliquer(j, plan, cible, crm):
    if plan.ref.id != cible.ref.id or plan.ref.execution != cible.ref.execution:
        raise Conflit("Parcours")
    cle = (cible.ref.id, cible.ref.revision)
    contenu = encoder([asdict(plan), asdict(cible)])
    with j.store.transaction() as db:
        courant(db, cible.ref)
        db.execute(
            "CREATE TABLE IF NOT EXISTS pr_corrections(parcours,revision,contenu,traces,PRIMARY KEY(parcours,revision))"
        )
        old = db.execute(
            "SELECT contenu,traces FROM pr_corrections WHERE parcours=? AND revision=?",
            cle,
        ).fetchone()
        if old:
            if old[0] != contenu:
                raise Conflit("Corrections différentes")
            return json.loads(old[1])
    traces = list(plan.refus)
    for c in plan.admis:
        t = dict(**c, accuse=False)
        traces.append(t)
        perso = c["fiche"] == "personne"
        if cible.etat not in ("commercial", "orientation_standard") or (
            perso and cible.etat != "commercial"
        ):
            t["rejet"] = "Cible non éligible"
            continue
        with j.store.transaction() as db:
            p = courant(db, cible.ref)
            row = db.execute(
                "SELECT * FROM pr_cibles WHERE cle=? AND parcours=? AND revision=?",
                (cible.cle, cible.ref.id, cible.ref.revision),
            ).fetchone()
            if (
                not row
                or row["etat"] != cible.etat
                or p["cible"] != cible.cle
                or p["transmission"] != "aucune"
                or (perso and not row["controle"])
            ):
                raise Conflit("Contrôle absent")
            if (
                c["champ"] == "email_nominatif"
                and c["apres"].strip().casefold() != cible.cle
            ):
                raise Conflit("Mauvaise cible")
            id = p[c["fiche"]]
        champ = c["champ"]
        lu, valeur, version = crm.lire(id, champ)
        t["version"] = version
        if lu != id or valeur != c["avant"]:
            t["rejet"] = "Modification concurrente"
            continue
        try:
            retour = crm.modifier(id, champ, valeur, c["apres"], version)
        except (TimeoutError, ConnectionError):
            retour = None
        lu, valeur, _ = crm.lire(id, champ)
        t["accuse"] = retour in (id, None) and lu == id and valeur == c["apres"]
        if not t["accuse"]:
            t["rejet"] = "Écriture non confirmée"
    with j.store.transaction() as db:
        courant(db, cible.ref)
        db.execute(
            "INSERT OR IGNORE INTO pr_corrections VALUES(?,?,?,?)",
            (*cle, contenu, encoder(traces)),
        )
        old = db.execute(
            "SELECT contenu,traces FROM pr_corrections WHERE parcours=? AND revision=?",
            cle,
        ).fetchone()
        if old[0] != contenu:
            raise Conflit("Corrections différentes")
        return json.loads(old[1])
