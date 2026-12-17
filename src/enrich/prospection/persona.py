from datetime import date

from .collecte import Ferme, Jour, Texte
from .journal import courant, encoder


class Signal(Ferme):
    parcours_id: Texte
    revision: int
    personne_id: Texte
    profil_id: Texte
    preuve_id: Texte
    date: Jour


def identifier(j, ref, lecture):
    """Lecture individuelle attestée par le connecteur, hors sortie libre du rôle."""
    with j.store.transaction() as db:
        p = courant(db, ref)
        if (
            lecture["personne_id"] != p["personne"]
            or lecture["individuel"] is not True
            or lecture["identite"] is not True
        ):
            return None
        signal = Signal(
            parcours_id=ref.id,
            revision=ref.revision,
            **{
                k: lecture[k] for k in ("personne_id", "profil_id", "preuve_id", "date")
            },
        )
        db.execute("CREATE TABLE IF NOT EXISTS pr_signaux(signal PRIMARY KEY)")
        db.execute(
            "INSERT OR IGNORE INTO pr_signaux VALUES(?)",
            (encoder(signal.model_dump()),),
        )
        return signal


def publications(lire, jour, *, identite, experience, fonction):
    if not (identite and experience and fonction):
        return []
    posts = [
        p
        for p in lire("posts")
        if p["langue"] in ("fr", "en")
        and p["professionnel"]
        and 0 <= (jour - date.fromisoformat(p["date"])).days <= 90
    ]
    return sorted(posts, key=lambda p: p["date"], reverse=True)[:5]
