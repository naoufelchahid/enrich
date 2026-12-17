"""Prise en charge et retour individuel sous le verrou global du journal."""

import json
import sys
from uuid import uuid4

from .capacite import disponible
from .cibles import initial
from .journal import Conflit, courant, encoder, opposition, reserver_dans
from .plan import creneau, lire_plan
from .reports import dernier, evenement, synchroniser
from .selection import choisir


def candidat(db, espace, now):
    if db.execute(
        "SELECT 1 FROM pr_parcours WHERE actif=1 OR report='en_attente'"
    ).fetchone():
        return None
    plan = lire_plan(db, espace)
    plage = creneau(plan, now)
    if not plage or not disponible(db, plage[0].date().isoformat(), plan.plafond):
        return None
    row = choisir(db, espace)
    return dict(row) if row else None


def prendre(j, espace, now, lire, historique, interdits, *, id=None):
    with j.store.transaction() as db:
        s = candidat(db, espace, now)
    if not s:
        return None
    personne = lire(s.copy())
    if personne.get("id") != s["personne"] or not personne.get("entreprise"):
        raise Conflit("Fiche absente")
    with j.store.transaction() as db:
        if candidat(db, espace, now) != s:
            return None
        ref = reserver_dans(
            db,
            id or uuid4().hex,
            espace,
            s["personne"],
            s["operation"],
            personne["entreprise"],
            s["generation"],
        )
        db.execute(
            "UPDATE pr_selections SET parcours=?,statut='En traitement' WHERE espace=? AND personne=? AND generation=?",
            (ref.id, espace, s["personne"], s["generation"]),
        )
        if opposition(db, s["personne"], None):
            evenement(db, courant(db, ref), "bloque", "Désinscription")
            return ref
        if (personne.get("version"), personne.get("statut")) != (
            s["version"],
            s["statut"],
        ):
            evenement(db, courant(db, ref), "examen", "Choix Twenty modifié")
            return ref
    return initial(j, ref, personne, historique, interdits)


def transmettre(j, ref, confirmer):
    def verifier(db):
        p = courant(db, ref)
        s = db.execute(
            "SELECT * FROM pr_selections WHERE parcours=? AND generation=? AND retrait IS NULL AND statut='En traitement'",
            (ref.id, ref.generation),
        ).fetchone()
        if (
            not s
            or p["etape"] != "commercial"
            or not db.execute(
                "SELECT 1 FROM pr_cibles WHERE parcours=? AND revision=? AND cle=? AND controle IS NOT NULL",
                (ref.id, ref.revision, p["cible"]),
            ).fetchone()
        ):
            raise Conflit("Prise en charge non confirmée")
        return {
            "parcours_id": ref.id,
            "revision": ref.revision,
            "personne_id": p["personne"],
            "selection_id": p["selection"],
            "generation": p["generation"],
            "version": s["version"],
            "etape": p["etape"],
            "cle": ref.execution,
        }

    with j.store.transaction() as db:
        req = verifier(db)
    if confirmer(req.copy()) is not True:
        raise Conflit("Projection non confirmée")
    with j.store.transaction() as db:
        if verifier(db) != req:
            raise Conflit()
        db.execute(
            """INSERT INTO pr_etapes(cle,parcours,revision,execution,noeud,operation,entree)
            VALUES(?,?,?,?,'individuel','transmettre',?) ON CONFLICT(cle) DO NOTHING""",
            (req["cle"], ref.id, ref.revision, ref.execution, encoder(req)),
        )
        if db.execute(
            "SELECT entree FROM pr_etapes WHERE cle=?", (req["cle"],)
        ).fetchone()[0] != encoder(req):
            raise Conflit("Transmission divergente")
    return req


def retour(j, ref, nom, lire, projeter):
    e = dernier(j, ref.id)
    if not e or e["revision"] != ref.revision:
        raise Conflit("Retour absent")
    if nom == "lire_journal":
        return
    if nom == "synchroniser" and synchroniser(j, ref.id, lire, projeter):
        return
    if nom == "confirmer" and e["accuse"]:
        return
    if nom == "liberer" and e["accuse"] and e["etape"] in ("valide", "incertain"):
        # Un report intermédiaire conserve le verrou pour la reprise du Sender.
        return
    if nom == "liberer" and e["etape"] in (
        "accepte",
        "refuse",
        "bloque",
        "erreur_redaction",
        "examen",
        "retire",
    ):
        j.liberer(ref)
        return
    raise Conflit("Retour incomplet")


def main():
    from evaluation.prospection.banc import OUT, Banc

    banc = Banc(json.load(sys.stdin)["task"])
    nom = sys.argv[1]
    banc.tracer(nom)

    def fichier(op):
        return OUT / ("report-" + op + ".json")

    def projeter(e):
        with fichier(e["operation"]).open("x") as f:
            json.dump(e, f)

    from datetime import UTC, datetime

    from .historique import Thunderbird
    from .verification import Controle

    now = datetime(2026, 12, 16, 10, tzinfo=UTC)
    j = banc.journal
    if nom == "lire_journal":
        phase = "retour" if banc.ref else "debut"
        print(
            encoder(
                {"output": None, "signals": {"decision": phase}, "diagnostic": None}
            )
        )
        return
    if nom == "lire_plan":
        with j.store.transaction() as db:
            if not creneau(lire_plan(db, "w"), now):
                raise Conflit("Plage fermée")
    elif nom == "choisir":
        with j.store.transaction() as db:
            s = candidat(db, "w", now)
            if not s:
                raise Conflit("File vide")
            (OUT / "choix.json").write_text(encoder(s))
    elif nom == "reserver":

        def personne(s):
            if s != json.loads((OUT / "choix.json").read_text()):
                raise Conflit()
            return {
                "id": "a",
                "entreprise": "e",
                "adresse": banc.adresse,
                "version": 1,
                "statut": "Prêt à envoyer",
                "preuve": Controle(banc.adresse, 1, 100, ["ok"]),
                "eligible": True,
            }

        h = Thunderbird(
            {"envoyes"},
            lambda: {"envoyes"},
            lambda d, o: {
                "version": 1,
                "messages": [],
                "hasMore": False,
                "truncated": False,
            },
        )
        if not prendre(j, "w", now, personne, h, (), id="p"):
            raise Conflit()
    elif nom == "transmettre":

        def confirmer(req):
            path = OUT / "prise.json"
            path.write_text(encoder(req))
            return json.loads(path.read_text()) == req

        transmettre(j, banc.ref, confirmer)
    else:
        retour(j, banc.ref, nom, lambda op: fichier(op).exists(), projeter)
    print("null")


if __name__ == "__main__":
    main()
