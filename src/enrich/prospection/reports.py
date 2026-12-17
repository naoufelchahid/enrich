from .journal import Conflit, courant, maintenant


def inscrire(db, ref, operation, etape, motif, version, tentative=None):
    row = courant(db, ref)
    db.execute(
        "INSERT INTO pr_evenements VALUES(?,?,?,?,?,?,?,?)",
        (
            operation,
            ref.id,
            ref.revision,
            row["personne"],
            maintenant(),
            motif,
            etape,
            tentative,
        ),
    )
    db.execute(
        "INSERT INTO pr_reports(operation,version) VALUES(?,?)", (operation, version)
    )
    db.execute(
        "UPDATE pr_parcours SET report='en_attente',etape=?,motif=? WHERE id=?",
        (etape, motif, ref.id),
    )


def acquitter(j, operation, version, incident=None):
    with j.store.transaction() as db:
        row = db.execute(
            "SELECT * FROM pr_reports JOIN pr_evenements USING(operation) WHERE operation=? AND version=?",
            (operation, version),
        ).fetchone()
        if not row:
            raise Conflit()
        if row["accuse"]:
            return
        db.execute(
            "UPDATE pr_reports SET accuse=?,incident=? WHERE operation=?",
            (None if incident else maintenant(), incident, operation),
        )
        db.execute(
            """UPDATE pr_parcours SET report='reussie' WHERE id=? AND NOT EXISTS
        (SELECT 1 FROM pr_reports JOIN pr_evenements USING(operation) WHERE parcours=? AND accuse IS NULL)""",
            (row["parcours"], row["parcours"]),
        )


def dernier(j, id):
    with j.store.transaction() as db:
        row = db.execute(
            "SELECT * FROM pr_evenements e JOIN pr_reports USING(operation) WHERE parcours=? ORDER BY e.rowid DESC LIMIT 1",
            (id,),
        ).fetchone()
        return dict(row) if row else None


def evenement(db, p, etape, motif, tentative=None):
    """Enregistrer aussi les résultats tardifs, sans réactiver la sélection."""
    from uuid import uuid4

    op = uuid4().hex
    db.execute(
        "INSERT INTO pr_evenements VALUES(?,?,?,?,?,?,?,?)",
        (
            op,
            p["id"],
            p["revision"],
            p["personne"],
            maintenant(),
            motif,
            etape,
            tentative,
        ),
    )
    db.execute(
        "INSERT INTO pr_reports(operation,version) VALUES(?,?)", (op, p["generation"])
    )
    db.execute(
        "UPDATE pr_parcours SET report='en_attente',etape=?,motif=? WHERE id=?",
        (etape, motif, p["id"]),
    )


def synchroniser(j, id, lire, projeter):
    """Le port confirme l'opération après écriture conditionnelle sur génération et version."""
    with j.store.transaction() as db:
        evenements = db.execute(
            """SELECT e.*,r.version,p.generation,p.retire,t.resultat FROM pr_evenements e
        JOIN pr_reports r USING(operation) JOIN pr_parcours p ON p.id=e.parcours
        LEFT JOIN pr_tentatives t ON t.id=e.tentative WHERE e.parcours=? AND r.accuse IS NULL ORDER BY e.rowid""",
            (id,),
        ).fetchall()
    for row in evenements:
        op = row["operation"]
        try:
            lu = lire(op)
            if lu is None or lu is False:
                projeter(dict(row))
                if lire(op) is not True:
                    raise OSError("Accusé manquant")
            elif lu is not True:
                raise OSError("Accusé incohérent")
        except OSError as exc:
            acquitter(j, op, row["version"], str(exc) or "Report interrompu")
            return False
        acquitter(j, op, row["version"])
    return True


def suivi(db, p):
    import json

    from .sender import SenderResult, statut_resultat

    essais = []
    statut = {
        "retire": "Non sélectionné",
        "examen": "À examiner",
        "erreur_redaction": "Erreur de rédaction",
        "bloque": "Bloqué",
        "incertain": "À examiner",
    }.get(p["etape"], "En traitement")
    for a in db.execute(
        "SELECT * FROM pr_tentatives WHERE parcours=? ORDER BY rowid", (p["id"],)
    ):
        r = SenderResult.model_validate_json(a["resultat"]) if a["resultat"] else None
        if (
            a["revision"] == p["revision"]
            and p["etape"] in ("valide", "refuse", "accepte", "incertain")
            and r
        ):
            statut = statut_resultat(r)
        essais.append(
            dict(
                **(
                    r.model_dump()
                    if r
                    else {
                        "tentative_id": a["id"],
                        "motif": "Engagement à rapprocher"
                        if a["engagement"]
                        else "Place réservée"
                        if a["place"]
                        else "Place libérée",
                        "suite": "rapprocher"
                        if a["engagement"]
                        else "contrôler"
                        if a["place"]
                        else "consigner",
                    }
                ),
                cible=a["cible"],
                revision=a["revision"],
                controles=json.loads(a["controles"] or "{}"),
                verification=json.loads(a["verification"] or "null"),
                rang=a["rang"],
            )
        )
    if p["echeance"] or p["motif"] == "Attente de plage ou capacité":
        statut = "En attente"
    events = [
        dict(e)
        for e in db.execute(
            "SELECT e.date,e.etape,e.motif,e.tentative,r.incident,r.accuse FROM pr_evenements e JOIN pr_reports r USING(operation) WHERE parcours=? ORDER BY e.rowid",
            (p["id"],),
        )
    ]
    return {
        "statut": statut,
        "report": p["report"],
        "echeance": p["echeance"],
        "tentatives": essais,
        "evenements": events,
    }
