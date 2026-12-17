"""Purge transactionnelle des pièces douze mois après la libération confirmée."""

from datetime import UTC, datetime


def anniversaire(date):
    date = date.astimezone(UTC)
    try:
        return date.replace(year=date.year + 1)
    except ValueError:  # 29 février
        return date.replace(year=date.year + 1, day=28)


def purger(store, instant):
    if instant.utcoffset() is None:
        raise ValueError("Fuseau requis")
    with store.transaction() as db:
        tables = {
            r[0]
            for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if "pr_clotures" not in tables:
            return 0
        candidats = db.execute("""
            SELECT c.parcours,c.date FROM pr_clotures c JOIN pr_parcours p ON p.id=c.parcours
            WHERE c.purge IS NULL AND p.actif=0 AND p.report='reussie'
            AND p.transmission IN ('aucune','close_sans_appel','accepte','refuse')
            AND NOT EXISTS (SELECT 1 FROM pr_tentatives t WHERE t.parcours=p.id
                AND t.engagement=1 AND t.cloture=0
                AND COALESCE(json_extract(t.resultat,'$.issue'),'') NOT IN ('accepte','refuse'))
            AND NOT EXISTS (SELECT 1 FROM pr_etapes e WHERE e.parcours=p.id AND e.resultat IS NULL)
            """).fetchall()
        n = 0
        for pid, date in candidats:
            if instant < anniversaire(datetime.fromisoformat(date)):
                continue
            args = (pid,)
            if (
                "pr_appels" in tables
                and db.execute(
                    "SELECT 1 FROM pr_appels WHERE dossier=? AND etat IN ('reserve','incertain')",
                    args,
                ).fetchone()
            ):
                continue
            if "pr_invitations" in tables:
                if db.execute(
                    """SELECT 1 FROM pr_invitations WHERE json_extract(signal,'$.parcours_id')=?
                    AND engagement=1 AND COALESCE(json_extract(resultat,'$.linkedin_invitation_status'),'Incertaine')='Incertaine'""",
                    args,
                ).fetchone():
                    continue
                db.execute(
                    "UPDATE pr_invitations SET signal=NULL WHERE json_extract(signal,'$.parcours_id')=?",
                    args,
                )
            if "pr_signaux" in tables:
                db.execute(
                    "DELETE FROM pr_signaux WHERE json_extract(signal,'$.parcours_id')=?",
                    args,
                )
            if "pr_appels" in tables:
                db.execute("DELETE FROM pr_appels WHERE dossier=?", args)
            db.execute("DELETE FROM pr_format WHERE json_extract(cle,'$[0]')=?", args)
            for table in (
                "pr_pieces",
                "pr_messages",
                "pr_corrections",
                "pr_verifications",
                "pr_etapes",
                "pr_revisions",
            ):
                if table in tables:
                    db.execute(f"DELETE FROM {table} WHERE parcours=?", args)
            db.execute("UPDATE pr_cibles SET controle=NULL WHERE parcours=?", args)
            db.execute(
                """UPDATE pr_tentatives SET controles=NULL,verification=NULL,identification=NULL,reservation=NULL
                       WHERE parcours=?""",
                args,
            )
            db.execute(
                "UPDATE pr_parcours SET ressources='{}',validation=NULL WHERE id=?",
                args,
            )
            db.execute(
                "UPDATE pr_clotures SET purge=? WHERE parcours=?",
                (instant.astimezone(UTC).isoformat(), pid),
            )
            n += 1
        return n
