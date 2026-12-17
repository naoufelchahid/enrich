from dataclasses import dataclass


@dataclass(frozen=True)
class Controle:
    cle: str
    revision: int
    date: int
    valeurs: list[str]


def verifier_nominatif(connecteur, cle, revision, depuis):
    # Seul cet appel nécessite la pile sectorielle et son client Apify.
    from enrich.nodes.verify import verdict

    try:
        preuve = connecteur(cle, revision)
        if (
            not isinstance(preuve, Controle)
            or preuve.cle != cle
            or type(preuve.revision) != int
            or preuve.revision != revision
            or type(preuve.date) != int
            or preuve.date < depuis
            or not isinstance(preuve.valeurs, list)
        ):
            return "examen", None
        etat = verdict(set(preuve.valeurs))
        if etat == "ok":
            return "commercial", preuve
        if etat == "invalid":
            return "bloque", None
    except (OSError, TypeError, ValueError, AttributeError, RuntimeError):
        # Une erreur de transport ou de décodage ne vaut jamais accord.
        return "examen", None
    return "examen", None


def verifier_standard(j, ref, connecteur, depuis, validation=None):
    from dataclasses import asdict

    from enrich.nodes.verify import verdict

    from .journal import Conflit, courant, encoder
    from .reports import evenement
    from .validation import resoudre_validation

    def cible(db):
        p = courant(db, ref)
        if (
            p["mode"] != "orientation_standard"
            or p["etape"] not in ("orientation_standard", "valide")
            or p["transmission"] not in ("aucune", "close_sans_appel")
        ):
            raise Conflit()
        if validation is not None:
            resoudre_validation(db, ref, validation)
        return p

    with j.store.transaction() as db:
        cle = cible(db)["cible"]
    resultat = "absence"
    preuve = None
    try:
        c = connecteur(cle, ref.revision)
        if (
            isinstance(c, Controle)
            and isinstance(c.valeurs, list)
            and all(isinstance(x, str) for x in c.valeurs)
        ):
            preuve = encoder(asdict(c))
            resultat = (
                verdict(set(c.valeurs))
                if c.cle == cle
                and type(c.revision) == int
                and c.revision == ref.revision
                and type(c.date) == int
                and c.date >= depuis
                else "périmé"
            )
    except (TypeError, ValueError, RuntimeError, OSError):
        resultat = "panne"
    with j.store.transaction() as db:
        p = cible(db)
        if (
            p["cible"] != cle
            or not db.execute(
                """UPDATE pr_cibles SET controle=? WHERE parcours=? AND revision=? AND cle=? AND etat='orientation_standard'""",
                (preuve if resultat == "ok" else None, ref.id, ref.revision, cle),
            ).rowcount
        ):
            raise Conflit()
        db.execute(
            "INSERT INTO pr_verifications VALUES(?,?,?,?,?,?)",
            (ref.id, ref.revision, cle, depuis, resultat, preuve),
        )
        if resultat == "ok":
            return "ok"
        etat = "bloque" if resultat == "invalid" else "examen"
        evenement(db, p, etat, "Vérification standard — " + resultat)
        db.execute("UPDATE pr_parcours SET validation=NULL WHERE id=?", (ref.id,))
        return etat
