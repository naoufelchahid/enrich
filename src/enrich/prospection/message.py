"""Assemblage déterministe hors des sessions natives."""

from hashlib import sha256

from .journal import Conflit, encoder
from .redaction import Contexte, ReviewerInput


def empreinte(m):
    return sha256(
        encoder({k: v for k, v in m.items() if k != "empreinte"}).encode()
    ).hexdigest()


def assembler(ctx, w, parcours, revision, cible, signature, prompt):
    e, t, p, b = w.email, w.tracabilite, w.personnalisation, ctx.brief_commercial
    if (
        e.destinataire_id,
        e.mode,
        w.corrections.version,
        t.version_profil_commercial,
        t.version_prompt,
        t.angle_retenu,
        t.variante_utilisee,
        p.niveau_personnalisation,
    ) != (
        ctx.destinataire_id,
        ctx.mode,
        ctx.version,
        ctx.version_profil_commercial,
        ctx.version_prompt,
        b and b.angle_retenu,
        b and b.variante_retenue,
        b and b.niveau_personnalisation,
    ):
        raise Conflit("Identité ou décision incohérente")
    if not signature.strip() or not cible or cible.count("@") != 1:
        raise Conflit("Signature ou cible absente")
    demande = w.structure_commerciale.appel_action
    refs = set(p.preuves_utilisees)
    controles = {
        "objet": bool(e.objet.strip()) and "\n" not in e.objet and "\r" not in e.objet,
        "longueur": 0 < len(e.corps.split()) <= 120,
        "demande": e.corps.count("?") == 1
        and demande.endswith("?")
        and e.corps.rstrip().endswith(demande)
        and bool(e.corps.rstrip()[: -len(demande)].strip()),
        "signature": signature.strip().casefold() not in e.corps.casefold(),
        "cible": True,
        "preuves": refs <= {s.id for s in ctx.sources}
        and (
            b.niveau_personnalisation != "A"
            or b.directives.fait_personnalisation.source in refs
            if b
            else refs == set(ctx.orientation.references_sources)
        ),
        "corrections": len(w.corrections.corrections_appliquees)
        == len(ctx.observations)
        and (
            not ctx.texte_precedent
            or (e.objet, e.corps)
            != (ctx.texte_precedent.objet, ctx.texte_precedent.corps)
        ),
    }
    m = {
        "parcours": parcours,
        "revision": revision,
        "version": ctx.version,
        "cible": cible,
        "expediteur": ctx.expediteur.model_dump(),
        "destinataire_id": e.destinataire_id,
        "mode": e.mode,
        "objet": e.objet,
        "corps": e.corps + "\n\n" + signature,
        "signature": signature,
        "profil": ctx.version_profil_commercial,
        "prompt": ctx.version_prompt,
        "prompt_reviewer": prompt,
        "controles": controles,
        "dossier": sha256(encoder(ctx.model_dump()).encode()).hexdigest(),
    }
    m["empreinte"] = empreinte(m)
    actions = {
        "objet": "Fournir un objet non vide sur une ligne",
        "longueur": "Limiter le corps à 120 mots",
        "demande": "Terminer par la seule question annoncée",
        "signature": "Enlever la signature ajoutée au corps",
        "preuves": "Citer les références du dossier dans la personnalisation",
        "corrections": "Modifier le texte et relier chaque observation à son changement",
    }
    return m, [
        {
            "passage": k,
            "faiblesse": "Contrôle formel en échec",
            "consequence": "Message non transmissible",
            "action": actions[k],
        }
        for k, v in controles.items()
        if not v
    ]


def relecture(ctx, m):
    if not all(m["controles"].values()) or empreinte(m) != m["empreinte"]:
        raise Conflit("Message non conforme")
    base = ctx.model_dump(include=set(Contexte.model_fields))
    base["version_prompt"] = m["prompt_reviewer"]
    return ReviewerInput(
        **base,
        cible=m["cible"],
        empreinte=m["empreinte"],
        controles=m["controles"],
        email={
            "destinataire_id": m["destinataire_id"],
            "mode": m["mode"],
            "objet": m["objet"],
            "corps": m["corps"],
            "langue": "fr",
        },
    )
