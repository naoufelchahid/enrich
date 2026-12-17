from dataclasses import asdict, dataclass, replace

from .journal import Conflit, Reference, courant, encoder, opposition
from .verification import verifier_nominatif


@dataclass(frozen=True)
class Cible:
    ref: Reference
    etat: str
    cle: str | None


def arbitrer(
    j,
    ref,
    plan,
    initial,
    connecteur,
    eligible,
    instant,
    *,
    depart=None,
    standards=(),
    historique=None,
    interdits=None,
):
    """Les standards sont les adresses officielles actuelles déjà attestées.
    eligible interroge les exclusions et l'historique global hors transaction.
    """
    if plan.ref != ref or depart not in (None, "fin", "ailleurs"):
        raise Conflit("Arbitrage")
    adresse = next(
        (c["apres"] for c in plan.admis if c["champ"] == "email_nominatif"), initial
    )
    options = {s.strip().casefold() for s in standards if s}
    cle = (
        adresse.strip().casefold()
        if not depart
        else next(iter(options))
        if depart == "ailleurs" and len(options) == 1
        else None
    )
    if (plan.doute and not depart) or not cle or cle.count("@") != 1:
        cle = None
    with j.store.transaction() as db:
        p = courant(db, ref)
        if p["transmission"] not in ("aucune", "close_sans_appel"):
            raise Conflit("Rapprochement requis")
        db.execute(
            "CREATE TABLE IF NOT EXISTS pr_cibles(cle PRIMARY KEY,parcours,revision,etat,controle)"
        )
        if p["cible"] and p["cible"] != initial.strip().casefold():
            raise Conflit("Ancienne cible")
        if depart or cle != initial.strip().casefold():
            db.execute(
                "DELETE FROM pr_cibles WHERE parcours=? AND revision=?",
                (ref.id, ref.revision),
            )
            ref = replace(ref, revision=ref.revision + 1)
            db.execute(
                "UPDATE pr_parcours SET revision=?,cible=NULL,redaction=0,validation=NULL WHERE id=?",
                (ref.revision, ref.id),
            )
            db.execute(
                "INSERT INTO pr_revisions VALUES(?,?,?)",
                (ref.id, ref.revision, p["ressources"]),
            )
        interdit = opposition(db, p["personne"], cle)
        if interdit:
            cle = None
        if cle:
            db.execute(
                "INSERT OR IGNORE INTO pr_cibles VALUES(?,?,?,'controle',NULL)",
                (cle, ref.id, ref.revision),
            )
            if not db.execute(
                "SELECT 1 FROM pr_cibles WHERE cle=? AND parcours=? AND revision=?",
                (cle, ref.id, ref.revision),
            ).fetchone():
                cle = None
        db.execute(
            "UPDATE pr_parcours SET cible=?,etape='controle' WHERE id=?", (cle, ref.id)
        )
    preuve = None
    etat = "bloque" if interdit else "examen"
    if cle:
        try:
            accord = (
                historique.initial(cle, interdits, eligible)
                if historique
                else eligible(cle)
            )
        except (OSError, ValueError, TypeError, RuntimeError):
            accord = None
        if accord is False:
            etat = "bloque"
        elif accord is True:
            if depart == "ailleurs":
                etat = "orientation_standard"
            else:
                etat, preuve = verifier_nominatif(
                    connecteur, cle, ref.revision, instant
                )
    with j.store.transaction() as db:
        p = courant(db, ref)
        if opposition(db, p["personne"], cle) and not interdit:
            raise Conflit("Désinscription")
        if p["cible"] != cle or p["transmission"] not in ("aucune", "close_sans_appel"):
            raise Conflit("Contrôle remplacé")
        if (
            cle
            and not db.execute(
                "UPDATE pr_cibles SET etat=?,controle=? WHERE cle=? AND parcours=? AND revision=?",
                (
                    etat,
                    encoder(asdict(preuve)) if preuve else None,
                    cle,
                    ref.id,
                    ref.revision,
                ),
            ).rowcount
        ):
            raise Conflit("Réservation perdue")
        db.execute(
            "UPDATE pr_parcours SET mode=?,etape=?,motif=? WHERE id=?",
            (
                "orientation_standard"
                if etat == "orientation_standard"
                else "commercial",
                etat,
                "Fin du poste sans nouvel employeur" if depart == "fin" else None,
                ref.id,
            ),
        )
    return Cible(ref, etat, cle)


def initial(j, ref, personne, historique, interdits):
    """La preuve Twenty préexiste à la réservation et désigne la même adresse."""
    from .consolidation import Plan
    from .reports import evenement

    adresse = personne.get("adresse") or ""
    if not adresse.strip() or not historique:
        etat, motif = "examen", "Adresse ou historique absent"
    else:
        cible = arbitrer(
            j,
            ref,
            Plan(ref, [], [], False),
            adresse,
            lambda cle, rev: personne.get("preuve"),
            lambda cle: personne.get("eligible"),
            0,
            historique=historique,
            interdits=interdits,
        )
        ref = cible.ref
        if cible.etat == "commercial":
            return ref
        etat = cible.etat
        motif = "Preuve ou historique incomplet"
        if not cible.cle:
            etat, motif = "bloque", "Adresse déjà réservée ou indisponible"
        elif etat == "bloque":
            motif = "Exclusion, domaine interdit, antécédent ou adresse invalide"
    with j.store.transaction() as db:
        evenement(db, courant(db, ref), etat, motif)
    return ref
