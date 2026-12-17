from .enveloppes import Entree
from .journal import Conflit, courant


def valider(j, ref, role, modele, raw):
    req = Entree[modele].model_validate(raw)
    with j.store.transaction() as db:
        courant(db, ref)
        if (req.parcours_id, req.revision, req.role) != (ref.id, ref.revision, role):
            raise Conflit("Identité incorrecte")
    return req
