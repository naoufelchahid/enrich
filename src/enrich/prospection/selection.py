from .journal import annuler, maintenant, opposition


def derniere(db, espace, id):
    return db.execute(
        "SELECT * FROM pr_selections WHERE espace=? AND personne=? ORDER BY generation DESC LIMIT 1",
        (espace, id),
    ).fetchone()


def choisir(db, espace):
    return db.execute(
        """SELECT * FROM pr_selections WHERE espace=? AND statut='Prêt à envoyer'
    AND retrait IS NULL AND parcours IS NULL ORDER BY date IS NULL,date,personne LIMIT 1""",
        (espace,),
    ).fetchone()


def modifier(db, espace, auteur, body):
    date = maintenant()
    resultats = []
    for item in body.personnes:
        id = item.id
        old = derniere(db, espace, id)
        v = old["version"] if old else 0
        g = old["generation"] if old else 0
        statut = old["statut"] if old else "Non sélectionné"
        motif = None
        ok = False
        if v != item.version:
            motif = "Version périmée"
        elif body.action == "selectionner":
            if opposition(db, id, None):
                motif = "Désinscription"
            elif statut not in ("Non sélectionné", "Bloqué", "Erreur de rédaction"):
                motif = "Sélection indisponible"
            elif db.execute(
                "SELECT 1 FROM pr_parcours WHERE workspace=? AND personne=? AND (actif=1 OR etape='examen' OR transmission IN ('engagee','incertain'))",
                (espace, id),
            ).fetchone():
                motif = "Parcours non résolu"
            else:
                g += 1
                v += 1
                statut = "Prêt à envoyer"
                db.execute(
                    "INSERT INTO pr_selections VALUES(?,?,?,?,?,?,?,NULL,NULL,?)",
                    (espace, id, g, statut, date, auteur, v, body.operation),
                )
                ok = True
        elif (
            not old
            or old["retrait"]
            or statut not in ("Prêt à envoyer", "En traitement", "En attente")
        ):
            motif = "Sélection inactive"
        else:
            p = db.execute(
                "SELECT * FROM pr_parcours WHERE id=? AND generation=? AND actif=1",
                (old["parcours"], g),
            ).fetchone()
            if old["parcours"] and not p:
                motif = "Parcours terminé"
            else:
                motif = annuler(db, p, True) if p else "Sélection retirée"
                if motif != "Tentative déjà engagée":
                    statut = "Non sélectionné"
                v += 1
                db.execute(
                    "UPDATE pr_selections SET retrait=?,statut=?,version=?,operation=? WHERE espace=? AND personne=? AND generation=?",
                    (date, statut, v, body.operation, espace, id, g),
                )
                ok = True
        resultats.append(
            {
                "id": id,
                "ok": ok,
                "motif": motif,
                "statut": statut,
                "version": v,
                "generation": g,
                "date": date
                if ok and body.action == "selectionner"
                else old["date"]
                if old
                else None,
                "operation": body.operation,
            }
        )
    return {"resultats": resultats}


def liste(db, espace, droits):
    import json

    return [
        dict(r)
        for r in db.execute(
            """SELECT s.personne AS id,s.version,
       CASE WHEN p.actif=1 AND p.etape='examen' THEN 'À examiner'
            WHEN p.actif=1 AND p.etape='bloque' THEN 'Bloqué'
            WHEN p.actif=1 AND (p.echeance IS NOT NULL OR p.motif='Attente de plage ou capacité') THEN 'En attente'
            ELSE s.statut END AS statut,
       s.date,s.generation,s.parcours,p.motif,p.report,p.echeance
    FROM pr_selections s LEFT JOIN pr_parcours p ON p.id=s.parcours
    WHERE s.espace=? AND s.personne IN (SELECT value FROM json_each(?))
    AND s.generation=(SELECT max(generation) FROM pr_selections WHERE espace=s.espace AND personne=s.personne)
    ORDER BY s.date IS NULL,s.date,s.personne""",
            (espace, json.dumps(sorted(droits))),
        )
    ]
