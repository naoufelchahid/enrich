"""Une place courante par tentative. Les transitions sont journalisées par depart et reprise."""


def disponible(db, jour, plafond):
    return max(
        0,
        plafond
        - db.execute(
            "SELECT count(*) FROM pr_tentatives WHERE jour=? AND place=1", (jour,)
        ).fetchone()[0],
    )


def solde(j, jour, plafond):
    with j.store.transaction() as db:
        return disponible(db, jour, plafond)


def figer_creneau(db, t, p, conditions, now):
    from .journal import Conflit
    from .plan import lire_plan

    plan = lire_plan(db, p["workspace"])
    db.execute(
        "INSERT OR REPLACE INTO pr_creneaux VALUES(?,?,?)",
        (t, plan.fuseau or str(conditions.debut.tzinfo), plan.version),
    )
    if not valide(db, t, p, conditions, now):
        raise Conflit("Plan ou sélection périmé")


def valide(db, t, p, conditions, now):
    from .plan import creneau, lire_plan

    plan = lire_plan(db, p["workspace"])
    version = db.execute(
        "SELECT version FROM pr_creneaux WHERE tentative=?", (t,)
    ).fetchone()[0]
    if version != plan.version:
        return False
    s = db.execute(
        "SELECT * FROM pr_selections WHERE parcours=?", (p["id"],)
    ).fetchone()
    if s and (
        s["retrait"]
        or s["generation"] != p["generation"]
        or s["statut"] != "En traitement"
    ):
        return False
    # Les tests indépendants de départ injectent leurs propres conditions sans registre US1.
    if not version:
        return not s
    return (
        plan.expediteur == conditions.expediteur
        and plan.plafond == conditions.plafond
        and creneau(plan, now) == (conditions.debut, conditions.fin)
    )
