import json
from hashlib import sha256

from pydantic import ValidationError

from .enveloppes import Sortie
from .journal import courant, encoder, maintenant
from .reports import inscrire


def controler(
    j,
    ref,
    role,
    operation,
    modele,
    raw,
    rang,
    *,
    version=None,
    effet_possible=False,
    date_reference=None,
    journal_atteste=None,
    tours_natifs=1,
):
    key = encoder([ref.id, ref.revision, role, operation, version])
    with j.store.transaction() as db:
        row = courant(db, ref)
        if role == "sender" and row["transmission"] in ("accepte", "refuse"):
            return {"etat": "consigner"}
        if effet_possible or row["transmission"] not in ("aucune", "close_sans_appel"):
            return {"etat": "rapprocher"}
        if type(tours_natifs) != int or tours_natifs < 1:
            raise ValueError("Tours natifs invalides")
        if type(rang) != int or not 0 <= rang <= 2:
            raise ValueError("Rang incorrect")
        old = db.execute(
            "SELECT rang,demande FROM pr_format WHERE cle=? ORDER BY rang DESC LIMIT 1",
            (key,),
        ).fetchone()
        if rang != (
            json.loads(old["demande"]).get("numero_correction_format") if old else 0
        ):
            if (
                old
                and old["rang"] == rang
                and json.loads(old["demande"])["derniere_sortie"] == raw
            ):
                return json.loads(old["demande"])
            return {"etat": "examen", "motif": "Rang périmé"}
        try:
            data = json.loads(raw) if isinstance(raw, str) else raw
            identite = {"parcours_id": ref.id, "revision": ref.revision, "role": role}
            if isinstance(data, dict) and any(
                k in data and encoder(data[k]) != encoder(v)
                for k, v in identite.items()
            ):
                return {"etat": "examen", "motif": "Identité ou révision incohérente"}
            return Sortie[modele].model_validate(data).model_dump()
        except ValidationError as exc:
            erreurs = [
                {"chemin": list(e["loc"]), "contrainte": e["msg"]} for e in exc.errors()
            ]
        except ValueError:
            erreurs = [{"chemin": [], "contrainte": "JSON invalide"}]
        rep = {
            "parcours_id": ref.id,
            "revision": ref.revision,
            "role": role,
            "date_reference": date_reference or maintenant()[:10],
            "derniere_sortie": raw,
            "erreurs": erreurs,
            "outils": [],
        }
        total = rang + tours_natifs - 1
        if total >= 2 or (role == "sender" and journal_atteste is None):
            rep.update(etat="examen", motif="Format épuisé ou journal absent")
            inscrire(
                db,
                ref,
                "format-" + sha256(key.encode()).hexdigest(),
                "examen",
                rep["motif"],
                ref.revision,
            )
        else:
            rep.update(numero_correction_format=total + 1)
            if role == "sender":
                rep["journal_atteste"] = journal_atteste
        db.execute("INSERT INTO pr_format VALUES(?,?,?)", (key, rang, encoder(rep)))
        return rep
