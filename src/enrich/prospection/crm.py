"""Le port applique le filtre sur ID, version et statut dans la mutation elle-même."""


def projeter(lire, patch, id, version, statut, apres):
    def confirme(p):
        return p.get("id") == id and all(p.get(k) == v for k, v in apres.items())

    avant = lire(id)
    if confirme(avant):
        return True
    if avant.get("id") != id or (avant.get("version"), avant.get("statut")) != (
        version,
        statut,
    ):
        return False
    try:
        if patch(id, avant, apres) != id:
            return False
    except (OSError, TimeoutError):
        pass
    return confirme(lire(id))
