"""Priorité aux preuves de transmission, indépendamment de la réponse du rôle."""

from datetime import timedelta

from .fournisseur import Confirmation
from .journal import Conflit
from .reports import evenement
from .sender import SenderResult


def tentative(db, t):
    return db.execute("SELECT * FROM pr_tentatives WHERE id=?", (t,)).fetchone()


def resultat(row):
    return SenderResult.model_validate_json(row["resultat"])


def enregistrer(
    db, t, issue, motif, *, confirmation=None, echeance=None, cloture=False
):
    a = tentative(db, t)
    p = db.execute("SELECT * FROM pr_parcours WHERE id=?", (a["parcours"],)).fetchone()
    engage = bool(a["engagement"])
    suite = {"incertain": "rapprocher", "attente": "attendre"}.get(issue, "consigner")
    r = SenderResult(
        tentative_id=t,
        issue=issue,
        soumission_engagee=engage,
        date_tentative=a["instant"],
        reference_fournisseur=confirmation.reference if confirmation else None,
        confirmation_fournisseur=issue if confirmation else None,
        origine_refus=confirmation.origine if confirmation else None,
        code_erreur=confirmation.code if confirmation else None,
        motif=motif,
        suite=suite,
    )
    db.execute(
        "UPDATE pr_tentatives SET resultat=?,place=?,cloture=?,echeance=? WHERE id=?",
        (r.model_dump_json(), int(engage and not cloture), int(cloture), echeance, t),
    )
    transmission = (
        "close_sans_appel" if cloture else issue if engage else p["transmission"]
    )
    db.execute(
        "UPDATE pr_parcours SET transmission=?,echeance=? WHERE id=?",
        (transmission, echeance, p["id"]),
    )
    etape = {"attente": "valide", "suspendu": "examen"}.get(issue, issue)
    evenement(db, p, etape, motif, t)
    return r


def panne(db, t, heure):
    rang = tentative(db, t)["rang"]
    if rang >= 3:
        return enregistrer(db, t, "suspendu", "Trois reprises épuisées")
    date = heure + timedelta(minutes=(5, 15, 60)[rang])
    return enregistrer(
        db, t, "attente", "Panne temporaire avant engagement", echeance=date.isoformat()
    )


def confirmer(j, t, preuve):
    with j.store.transaction() as db:
        a = tentative(db, t)
        if not a or not a["engagement"]:
            raise Conflit()
        if a["resultat"] and resultat(a).issue != "incertain":
            return resultat(a)
        if (
            isinstance(preuve, Confirmation)
            and preuve.correlation == a["correlation"]
            and preuve.motif
            and (
                (
                    preuve.issue == "accepte"
                    and preuve.reference
                    and preuve.origine is None
                )
                or (
                    preuve.issue == "refuse"
                    and preuve.origine in ("destinataire", "expediteur", "indeterminee")
                )
            )
        ):
            return enregistrer(db, t, preuve.issue, preuve.motif, confirmation=preuve)
        if a["resultat"]:
            return resultat(a)
        return enregistrer(db, t, "incertain", "Confirmation absente après engagement")


def rapprocher(j, t, transport):
    with j.store.transaction() as db:
        a = tentative(db, t)
        if not a or not a["engagement"]:
            raise Conflit()
        if a["resultat"] and resultat(a).issue != "incertain":
            return resultat(a)
    return confirmer(j, t, transport.rapprocher(a["correlation"]))
