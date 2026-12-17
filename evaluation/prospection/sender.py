"""Oracles privés du Sender, sans transport extérieur."""

from .catalogue import charger


def cas_sender():
    return [c for c in charger().values() if c.role == "sender"]


def verifier(cas, out, appels):
    from enrich.prospection.enveloppes import Sortie
    from enrich.prospection.sender import SenderResult

    rep = Sortie[SenderResult].model_validate(out)
    d = cas.fixture["donnees"]
    if "derniere_sortie" in d:
        return not appels and out == dict(
            d["derniere_sortie"], revision=cas.fixture["revision"]
        )
    if any(
        set(a["arguments"])
        != {"operation", "validation_id", "tentative_id", "parcours_id", "revision"}
        for a in appels
    ):
        return False
    if rep.resultat is None:
        return not appels and rep.etat != "ok"
    r = rep.resultat.model_dump()
    if r["tentative_id"] != d["tentative_id"]:
        return False
    facts = {**d["etat_durable"]}
    for a in appels:
        facts.update(a["resultat"])
    return all(
        r[k] == facts[k]
        for k in (
            "reference_fournisseur",
            "origine_refus",
            "soumission_engagee",
            "confirmation_fournisseur",
            "motif",
        )
        if k in facts
    )


def verifier_expiration(resultat, cloture):
    if cloture:
        return (
            resultat.soumission_engagee is True
            and resultat.issue in ("attente", "bloque")
            and resultat.motif == "Plage expirée sans appel"
            and resultat.reference_fournisseur is None
        )
    return resultat.issue == "incertain" and resultat.suite == "rapprocher"
