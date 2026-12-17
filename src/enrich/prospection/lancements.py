"""Les commandes de pilotage survivent à la création et à la libération du parcours."""

import json
from datetime import datetime
from uuid import uuid4

from .capacite import disponible
from .journal import Conflit, encoder
from .pilotage import candidat
from .plan import creneau, lire_plan


def reprise_sender(db, p, instant, req):
    a = db.execute(
        """SELECT * FROM pr_tentatives WHERE parcours=? AND revision=?
        ORDER BY rowid DESC LIMIT 1""",
        (p["id"], p["revision"]),
    ).fetchone()
    if not a or not a["resultat"]:
        return False
    issue = json.loads(a["resultat"])["issue"]
    if issue == "incertain" and a["engagement"] and not a["cloture"]:
        req.update(operation="rapprocher", tentative_id=a["id"])
    elif (
        issue == "attente"
        and p["etape"] == "valide"
        and not p["retire"]
        and not a["place"]
    ):
        if p["echeance"] and instant < datetime.fromisoformat(p["echeance"]):
            return False
        plan = lire_plan(db, p["workspace"])
        plage = creneau(plan, instant)
        if plan.version and (
            not plage or not disponible(db, plage[0].date().isoformat(), plan.plafond)
        ):
            return False
        req.update(operation="soumettre", tentative_id=uuid4().hex)
    else:
        return False
    req.update(etape="sender", validation_id=a["validation"])
    return True


def prochaine(db, espace, instant):
    # Observer le pilote d'origine même si son script a déjà créé la commande suivante.
    row = db.execute("""SELECT * FROM pr_etapes WHERE resultat IS NULL AND
        ((noeud='pilotage' AND (operation='debut' OR operation LIKE 'retour%')) OR
        (noeud='individuel' AND (operation='transmettre' OR operation LIKE 'sender:%'))) ORDER BY rowid LIMIT 1""").fetchone()
    p = db.execute("SELECT * FROM pr_parcours WHERE actif=1").fetchone()
    if row:
        req = json.loads(row["entree"])
        if req.get("espace", espace) != espace:
            return
        if row["noeud"] == "individuel" and row["etat"] == "prete":
            if not p or p["execution"] != row["execution"] or p["workspace"] != espace:
                return
            if (
                p["revision"] != row["revision"]
                or (p["retire"] and req.get("operation") != "rapprocher")
                or (row["operation"] == "transmettre" and p["etape"] != "commercial")
                or (req.get("operation") == "soumettre" and p["etape"] != "valide")
            ):
                db.execute(
                    "UPDATE pr_etapes SET etat='annulee',resultat='null' WHERE cle=?",
                    (row["cle"],),
                )
                return
        return row
    cle = uuid4().hex
    req = {"cle": cle, "espace": espace}
    noeud = "pilotage"
    operation = "debut"
    if p:
        if p["workspace"] != espace:
            return
        req.update(
            parcours_id=p["id"],
            revision=p["revision"],
            personne_id=p["personne"],
            selection_id=p["selection"],
            generation=p["generation"],
        )
        if p["report"] == "en_attente":
            req["phase"] = "retour"
            operation = "retour:" + cle
        elif p["report"] == "reussie" and reprise_sender(db, p, instant, req):
            noeud = "individuel"
            operation = "sender:" + cle
        else:
            return
    elif candidat(db, espace, instant):
        req.update(phase="debut")
    else:
        return
    db.execute(
        """INSERT INTO pr_etapes(cle,parcours,revision,execution,noeud,operation,entree)
        VALUES(?,?,?,?,?,?,?)""",
        (
            cle,
            req.get("parcours_id"),
            req.get("revision"),
            p["execution"] if p else cle,
            noeud,
            operation,
            encoder(req),
        ),
    )
    return db.execute("SELECT * FROM pr_etapes WHERE cle=?", (cle,)).fetchone()


def achever(db, row, run, data):
    req = json.loads(row["entree"])
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("references"), list)
        or type(data.get("duree")) not in (float, int)
        or data["duree"] < 0
    ):
        raise Conflit("Retour incomplet")
    attendus = {"cle": row["cle"]}
    if row["parcours"]:
        p = db.execute(
            "SELECT * FROM pr_parcours WHERE id=? AND execution=?",
            (row["parcours"], row["execution"]),
        ).fetchone()
        if (
            not p
            or p["revision"] < row["revision"]
            or not db.execute(
                "SELECT 1 FROM pr_revisions WHERE parcours=? AND revision=?",
                (p["id"], p["revision"]),
            ).fetchone()
        ):
            raise Conflit("Exécution remplacée")
        attendus.update(
            parcours_id=p["id"],
            revision=p["revision"],
            personne_id=p["personne"],
            selection_id=p["selection"],
        )
        if row["noeud"] == "individuel":
            if (
                not p["actif"]
                or not p["report"]
                or data.get("etat") != p["etape"]
                or data.get("motif") != p["motif"]
            ):
                raise Conflit("Retour sans preuve durable")
            for tentative in db.execute(
                "SELECT resultat FROM pr_tentatives WHERE parcours=? AND revision=? AND resultat IS NOT NULL",
                (p["id"], p["revision"]),
            ):
                reference = json.loads(tentative[0])["reference_fournisseur"]
                if reference and reference not in data["references"]:
                    raise Conflit("Référence fournisseur perdue")
        elif p["report"] != "reussie" or (
            p["actif"] and p["etape"] not in ("valide", "incertain")
        ):
            raise Conflit("Report inachevé")
    if (
        any(encoder(data.get(k)) != encoder(v) for k, v in attendus.items())
        or req["cle"] != row["cle"]
    ):
        raise Conflit("Retour périmé")
    if not db.execute(
        """UPDATE pr_etapes SET etat='terminee',resultat=?,duree=?
        WHERE cle=? AND run=? AND resultat IS NULL""",
        (encoder(data), data["duree"], row["cle"], run),
    ).rowcount:
        raise Conflit("Lancement remplacé")
