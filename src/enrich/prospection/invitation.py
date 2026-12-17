import json

from .journal import Conflit, encoder, maintenant


def inviter(j, signal, appel=None, *, limite=False, deja_invite=False):
    if not signal:
        return None
    profil = signal.profil_id
    preuve = encoder(signal.model_dump())
    with j.store.transaction() as db:
        if not db.execute(
            "SELECT 1 FROM pr_signaux WHERE signal=?", (preuve,)
        ).fetchone():
            raise Conflit("Identité non attestée")
        db.execute(
            "CREATE TABLE IF NOT EXISTS pr_invitations(profil_id PRIMARY KEY,signal,engagement,resultat)"
        )
        old = db.execute(
            "SELECT resultat FROM pr_invitations WHERE profil_id=?", (profil,)
        ).fetchone()
        if old:
            return json.loads(old[0])
        motif = (
            "Limite LinkedIn atteinte"
            if limite
            else "Déjà invité"
            if deja_invite
            else "Intégration désactivée"
            if not appel
            else None
        )
        r = {
            "linkedin_invitation_status": "Ignorée" if motif else "Incertaine",
            "linkedin_invitation_motif": motif or "Réponse inconnue",
            "linkedin_invitation_date": None if motif else maintenant(),
            "linkedin_invitation_reference": None,
        }
        db.execute(
            "INSERT INTO pr_invitations VALUES(?,?,?,?)",
            (profil, preuve, motif is None, encoder(r)),
        )
    if motif:
        return r
    try:
        rep = appel(profil)
        if rep["etat"] == "limite":
            r.update(
                linkedin_invitation_status="Ignorée",
                linkedin_invitation_motif="Limite LinkedIn atteinte",
            )
        elif rep["etat"] == "envoyee":
            r.update(
                linkedin_invitation_status="Envoyée",
                linkedin_invitation_motif=None,
                linkedin_invitation_reference=rep.get("reference"),
            )
        elif rep["etat"] == "refusee":
            r.update(
                linkedin_invitation_status="Refusée",
                linkedin_invitation_motif="Refus LinkedIn",
            )
    except Exception:  # noqa: BLE001 - isoler toute panne du connecteur LinkedIn
        return r
    with j.store.transaction() as db:
        db.execute(
            "UPDATE pr_invitations SET resultat=? WHERE profil_id=?",
            (encoder(r), profil),
        )
    return r
