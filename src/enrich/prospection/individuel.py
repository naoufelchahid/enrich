"""Nœuds script Zeroshot. Seul le banc isolé fournit les adaptateurs de recette."""

import json
import sys
from dataclasses import asdict

from .cibles import Cible, arbitrer
from .collecte import PersonaInput, PersonaResult, ResearchInput, ResearchResult
from .consolidation import Plan, appliquer, consolider
from .decision import DecisionInput, DecisionResult, verifier_decision
from .entree import valider
from .enveloppes import Sortie
from .invitation import inviter
from .journal import Conflit, Reference, courant, encoder
from .persona import Signal, identifier
from .redaction import WriterInput
from .revue import ouvrir, reprendre, traiter
from .validation import resoudre_validation

MODELES = {
    "recherche": (ResearchInput, ResearchResult),
    "persona": (PersonaInput, PersonaResult),
    "angle": (DecisionInput, DecisionResult),
}


def executer(nom, data, banc):
    j, ref = banc.journal, banc.ref
    if nom.startswith("fin_"):
        return None
    if nom == "invitation":
        signal = data["identification_valide"]
        inviter(j, Signal.model_validate(signal) if signal else None, banc.invitation)
        return None
    with j.store.transaction() as db:
        courant(db, ref)
    if nom == "ouvrir":
        d = DecisionInput.model_validate(data["dossier"])
        brief = data["angle_valide"]
        if not brief:
            raise Conflit("Décision absente")
        ctx = WriterInput(
            date_reference=d.date_reference,
            mode=d.mode,
            activite=d.activite,
            fonction=d.fonction,
            sources=d.sources,
            version=1,
            version_profil_commercial=d.version_profil_commercial,
            version_prompt="writer-v1",
            expediteur={"nom": "Samir Idrissi", "fonction": "Consultant"},
            destinataire_id="a",
            **{
                ("brief_commercial" if d.mode == "commercial" else "orientation"): brief
            },
        )
        ouvrir(j, ref, ctx, "Samir Idrissi\nConsultant", "reviewer-v1")
        return None
    if nom in ("auteur", "correction", "validation"):
        with j.store.transaction() as db:
            p = courant(db, ref)
            if nom == "validation":
                if p["etape"] != "valide":
                    return None
                resoudre_validation(db, ref, p["validation"])
                return p["validation"]
            if nom == "auteur":
                return p["etape"]
            return "continuer" if p["etape"] in ("writer", "reviewer") else "fin"
    if nom == "entree_sender":
        from evaluation.prospection.banc import demander

        return demander(banc, data["jeton"])
    if nom == "depart_controle":
        from evaluation.prospection.banc import sender

        return sender(banc, data["jeton"], data["operation"])
    if nom == "sortie_sender":
        from .sender import SenderInput, SenderResult, fiche
        from .sender import consolider as consolider_sender

        ctx = valider(
            j, ref, "sender", SenderInput, data["in_sender"]["entree"]
        ).donnees
        with j.store.transaction() as db:
            preuve = fiche(db, ctx.tentative_id)
        retour = Sortie[SenderResult].model_validate_json(data["out_sender"])
        if (retour.parcours_id, retour.revision, retour.role) != (
            ref.id,
            ref.revision,
            "sender",
        ):
            raise Conflit()
        banc.conserver(
            "sender",
            consolider_sender(retour.resultat, preuve, ctx).model_dump(mode="json"),
        )
        return None
    if nom in ("entree_writer", "entree_reviewer"):
        role = nom[7:]
        ctx, correction = reprendre(j, ref, role)
        donnees = ctx.model_dump()
        banc.simulation_message(role, donnees)
        return {
            "instructions": banc.ressources(role),
            "entree": {
                "parcours_id": ref.id,
                "revision": ref.revision,
                "role": role,
                "donnees": donnees,
            },
            "correction": correction,
        }
    if nom in ("sortie_writer", "sortie_reviewer"):
        role = nom[7:]
        initial = data["in_" + role]
        v = initial["entree"]["donnees"]["version"]
        rang = (initial["correction"] or {}).get("numero_correction_format", 0)
        rep = traiter(j, ref, role, v, data["out_" + role], rang)
        if rep.get("etat") in ("panne", "attente"):
            raise Conflit("Reprise technique requise")
        return None
    if nom.startswith("entree_"):
        role = nom[7:]
        r = "persona" if role == "identification" else role
        donnees = banc.entree(role, data)
        req = valider(
            j,
            ref,
            r,
            MODELES[r][0],
            {
                "parcours_id": ref.id,
                "revision": ref.revision,
                "role": r,
                "donnees": donnees,
            },
        )
        return {
            "instructions": banc.ressources(role),
            "entree": req.model_dump(exclude_unset=True),
        }
    if nom == "sortie_identification":
        lecture = banc.lecture(data["out_identification"])
        signal = identifier(j, ref, lecture)
        return signal.model_dump() if signal else None
    if nom.startswith("sortie_"):
        role = nom[7:]
        out = Sortie[MODELES[role][1]].model_validate(data["out_" + role])
        if (out.parcours_id, out.revision, out.role) != (ref.id, ref.revision, role):
            raise Conflit("Sortie périmée")
        banc.conserver(role, out.model_dump())
        if out.etat != "ok":
            raise Conflit(out.motif)
        if role == "angle":
            entree = DecisionInput.model_validate(banc.decision())
            brief = verifier_decision(ref.id, entree, out.resultat)
            banc.conserver("transmission", brief)
            return brief
        return out.resultat.model_dump()
    if nom == "consolider":
        r = ResearchResult.model_validate(data["recherche_valide"])
        p = PersonaResult.model_validate(data["persona_valide"])
        if not r.issue or (r.identite_confirmee and not r.identite_confirmee.valeur):
            raise Conflit("Recherche suspendue")
        propositions = []
        preuves = {}
        for prefix, branche in (("r", r), ("p", p)):
            for c in branche.corrections_crm:
                source = next(s for s in branche.sources if s.id == c.preuve)
                key = prefix + ":" + c.preuve + ":" + c.champ
                preuves[key] = banc.attester(source, c)
                propositions.append(dict(c.model_dump(), preuve=key))
        plan = consolider(
            j,
            ref,
            ref,
            propositions,
            preuves,
            banc.jour,
            contradictions=[c.champ for c in r.contradictions + p.contradictions],
        )
        return asdict(plan)
    brut = data["plan"]
    plan = Plan(**{**brut, "ref": Reference(**brut["ref"])})
    if nom == "arbitrer":
        return asdict(
            arbitrer(
                j,
                ref,
                plan,
                banc.adresse,
                banc.verifier,
                banc.eligible,
                banc.instant,
                depart=banc.depart(),
                standards=banc.standards(),
            )
        )
    if nom == "appliquer":
        c = data["cible"]
        cible = Cible(**{**c, "ref": Reference(**c["ref"])})
        traces = appliquer(j, plan, cible, banc.crm)
        banc.conserver("corrections", traces)
        if cible.etat not in ("commercial", "orientation_standard") or any(
            not t["accuse"]
            and t["champ"] == "email_nominatif"
            and cible.etat == "commercial"
            for t in traces
        ):
            raise Conflit("Cible à examiner")
        return banc.decision()
    raise ValueError(nom)


def main():
    # Injection disponible uniquement dans l'espace éphémère du banc.
    from evaluation.prospection.banc import Banc

    nom = sys.argv[1]
    raw = json.load(sys.stdin)
    data = {
        k: v if k in ("out_writer", "out_reviewer", "out_sender") else json.loads(v)
        for k, v in raw.items()
        if k != "task"
    }
    banc = Banc(raw.get("task", "sonde"))
    banc.tracer(nom)
    result = executer(nom, data, banc)
    if nom in ("auteur", "correction"):
        print(
            encoder(
                {"output": None, "signals": {"decision": result}, "diagnostic": None}
            )
        )
        return
    print(
        encoder(
            None
            if nom.startswith("fin_")
            or nom
            in (
                "invitation",
                "ouvrir",
                "sortie_writer",
                "sortie_reviewer",
                "sortie_sender",
            )
            else {"valeur": encoder(result)}
        )
    )


if __name__ == "__main__":
    main()
