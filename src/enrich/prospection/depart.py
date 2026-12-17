"""Une réservation, une transition irréversible, un seul détenteur du droit d'appel."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from .capacite import disponible, figer_creneau, solde, valide
from .fournisseur import Expiration
from .historique import domaine
from .journal import Conflit, courant, opposition
from .reprise import confirmer, enregistrer, panne, rapprocher, resultat, tentative
from .sender import Controles, Identification, SenderResult, Verification
from .validation import resoudre_validation
from .verification import verifier_standard


@dataclass(frozen=True)
class Conditions:
    debut: datetime
    fin: datetime
    plafond: int
    expediteur: str
    signature: str
    selection: bool
    autorise: bool
    interdits: tuple | None


__all__ = ["Conditions", "Depart", "solde"]


def sans_effet(t, issue, motif):
    return SenderResult(
        tentative_id=t,
        issue=issue,
        motif=motif,
        suite="attendre" if issue == "attente" else "consigner",
        soumission_engagee=False,
        date_tentative=None,
        reference_fournisseur=None,
        confirmation_fournisseur=None,
        origine_refus=None,
        code_erreur=None,
    )


def preuve(db, p):
    c = json.loads(
        db.execute(
            "SELECT controle FROM pr_cibles WHERE cle=? AND parcours=? AND revision=?",
            (p["cible"], p["id"], p["revision"]),
        ).fetchone()[0]
        or "{}"
    )
    if (
        c.get("cle") != p["cible"]
        or c.get("revision") != p["revision"]
        or c.get("valeurs") != ["ok"]
        or type(c.get("date")) != int
    ):
        raise Conflit("Contrôle positif absent")
    standard = p["mode"] == "orientation_standard"
    return Verification(
        type_adresse="standard" if standard else "nominative",
        verification_requise=standard,
        source_verification="account56/email-verifier",
        resultat_verification="ok",
        date_verification=datetime.fromtimestamp(c["date"], UTC),
        motif_verification="Contrôle positif lié à la cible",
    )


class Depart:
    def __init__(self, session, lire, absent, transport, horloge, verificateur=None):
        self.session = session
        self.j, self.ref = session.journal, session.ref
        self.lire, self.absent, self.transport, self.horloge, self.verificateur = (
            lire,
            absent,
            transport,
            horloge,
            verificateur,
        )

    def depart_controle(
        self, operation, parcours_id, revision, validation_id, tentative_id
    ):
        j, ref, t = self.j, self.ref, tentative_id
        self.session.autoriser("depart_controle", ref, "sender")
        if (
            type(revision) != int
            or (ref.id, ref.revision) != (parcours_id, revision)
            or not isinstance(t, str)
            or not t
            or operation not in ("verifier_standard", "soumettre", "rapprocher")
        ):
            raise Conflit("Référence ou opération")
        with j.store.transaction() as db:
            a = tentative(db, t)
            if operation == "rapprocher" and not a:
                raise Conflit()
            if a:
                if (a["parcours"], a["revision"], a["validation"]) != (
                    ref.id,
                    revision,
                    validation_id,
                ):
                    raise Conflit()
                if a["resultat"] and operation != "rapprocher":
                    return resultat(a)
                if a["engagement"] and operation != "rapprocher":
                    return self._incertain(a)
            if operation != "rapprocher":
                if db.execute(
                    "SELECT retire FROM pr_parcours WHERE id=?", (ref.id,)
                ).fetchone()[0]:
                    raise Conflit("Sélection retirée")
                m = resoudre_validation(db, ref, validation_id)
                if operation == "soumettre":
                    preuve(db, courant(db, ref))
        if operation == "rapprocher":
            return rapprocher(j, t, self.transport)
        if operation == "verifier_standard":
            if a or not self.verificateur:
                raise Conflit()
            return verifier_standard(
                j,
                ref,
                self.verificateur,
                int(self.horloge().timestamp()),
                validation_id,
            )
        from copy import deepcopy

        plan = self.lire(deepcopy(m))
        if (
            not isinstance(plan, Conditions)
            or not plan.debut.tzinfo
            or not plan.fin.tzinfo
            or type(plan.plafond) != int
        ):
            raise Conflit("Plan invalide")
        with j.store.transaction() as db:
            p = courant(db, ref)
            if resoudre_validation(db, ref, validation_id) != m:
                raise Conflit()
            verif = preuve(db, p)
            a = tentative(db, t)
            if a:
                if (a["parcours"], a["revision"], a["validation"]) != (
                    ref.id,
                    revision,
                    validation_id,
                ):
                    raise Conflit()
                if a["resultat"]:
                    return resultat(a)
                if a["engagement"] or not a["place"]:
                    raise Conflit()
                # Un nouveau contrôle invalide le détenteur précédent avant engagement.
                db.execute("DELETE FROM pr_tentatives WHERE id=?", (t,))
            if db.execute(
                "SELECT 1 FROM pr_tentatives WHERE parcours=? AND place=1", (ref.id,)
            ).fetchone():
                raise Conflit()
            now = self.horloge()
            jour = now.astimezone(plan.debut.tzinfo).date().isoformat()
            if (
                not plan.expediteur
                or plan.signature != m["signature"]
                or plan.autorise is not True
                or plan.selection is not True
                or opposition(db, p["personne"], p["cible"])
            ):
                from .reports import evenement

                evenement(
                    db, p, "bloque", "Sélection, exclusion ou signature incompatible"
                )
                return sans_effet(t, "bloque", "Conditions invalides")
            if p["echeance"] and now < datetime.fromisoformat(p["echeance"]):
                return sans_effet(t, "attente", "Reprise différée")
            if (
                not plan.debut <= now < plan.fin
                or disponible(db, jour, plan.plafond) == 0
            ):
                db.execute(
                    "UPDATE pr_parcours SET motif='Attente de plage ou capacité' WHERE id=?",
                    (ref.id,),
                )
                return sans_effet(t, "attente", "Attente de plage ou capacité")
            rang = p["technique"] + int(bool(p["echeance"]))
            db.execute(
                "UPDATE pr_parcours SET technique=?,echeance=NULL WHERE id=?",
                (rang, ref.id),
            )
            ident = Identification(
                tentative_id=t,
                destinataire_id=m["destinataire_id"],
                expediteur_id=plan.expediteur,
                mode=m["mode"],
                version_message=m["version"],
                empreinte_message=m["empreinte"],
                validation_id=validation_id,
            )
            controles = Controles(
                validation_reviewer=True,
                conformite_message=True,
                selection_contact=True,
                creneau_autorise=True,
                capacite_disponible=True,
                domaine_autorise=None,
                absence_doublon_enrich=None,
                absence_doublon_thunderbird=None,
                historique_complet=None,
            )
            reserve = uuid4().hex
            figer_creneau(db, t, p, plan, now)
            db.execute(
                """INSERT INTO pr_tentatives(id,parcours,revision,validation,cible,jour,instant,fin,controles,identification,verification,rang,reservation)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    t,
                    ref.id,
                    revision,
                    validation_id,
                    p["cible"],
                    jour,
                    now.isoformat(),
                    plan.fin.isoformat(),
                    controles.model_dump_json(),
                    ident.model_dump_json(),
                    verif.model_dump_json(),
                    rang,
                    reserve,
                ),
            )
        controles.domaine_autorise = domaine(m["cible"], plan.interdits)
        erreur = None
        if controles.domaine_autorise is True:
            with j.store.transaction() as db:
                controles.absence_doublon_enrich = not db.execute(
                    "SELECT 1 FROM pr_tentatives WHERE cible=? AND engagement=1 AND cloture=0",
                    (m["cible"],),
                ).fetchone()
            if controles.absence_doublon_enrich:
                try:
                    absent = self.absent(m["cible"])
                    controles.absence_doublon_thunderbird = (
                        absent if type(absent) == bool else None
                    )
                    controles.historique_complet = absent is True
                    if absent is True and self.lire(deepcopy(m)) != plan:
                        erreur = "Conditions modifiées"
                except OSError:
                    erreur = "panne"
        with j.store.transaction() as db:
            a = tentative(db, t)
            p = db.execute("SELECT * FROM pr_parcours WHERE id=?", (ref.id,)).fetchone()
            if not a or a["reservation"] != reserve:
                raise Conflit("Réservation remplacée")
            if a["resultat"]:
                return resultat(a)
            if not a["place"]:
                return sans_effet(t, "bloque", p["motif"])
            if a["engagement"]:
                return self._incertain(a)
            db.execute(
                "UPDATE pr_tentatives SET controles=? WHERE id=?",
                (controles.model_dump_json(), t),
            )
            now = self.horloge()
            if opposition(db, p["personne"], p["cible"]) or p["retire"]:
                return enregistrer(db, t, "bloque", "Retrait ou désinscription")
            try:
                if (
                    resoudre_validation(db, ref, validation_id) != m
                    or preuve(db, p) != verif
                ):
                    raise Conflit()
            except Conflit:
                return enregistrer(db, t, "suspendu", "Validation périmée")
            if erreur == "panne":
                return panne(db, t, now)
            if erreur:
                return enregistrer(db, t, "suspendu", erreur)
            for k, motif in (
                ("domaine_autorise", "Domaine interdit"),
                ("absence_doublon_enrich", "Antécédent Enrich"),
                ("absence_doublon_thunderbird", "Antécédent Thunderbird"),
            ):
                valeur = getattr(controles, k)
                if valeur is False:
                    return enregistrer(db, t, "bloque", motif)
                if valeur is None:
                    return enregistrer(db, t, "suspendu", "Contrôle incomplet — " + k)
            if (
                not plan.debut <= now < plan.fin
                or now.astimezone(plan.debut.tzinfo).date().isoformat() != jour
                or not disponible(db, jour, plan.plafond + 1)
                or not valide(db, t, p, plan, now)
            ):
                return enregistrer(db, t, "attente", "Plage ou capacité indisponible")
            cle = uuid4().hex
            if not db.execute(
                """UPDATE pr_tentatives SET engagement=1,correlation=? WHERE id=? AND place=1 AND engagement=0 AND validation=? AND revision=? AND parcours=?""",
                (cle, t, validation_id, revision, ref.id),
            ).rowcount:
                raise Conflit()
            db.execute(
                "UPDATE pr_parcours SET transmission='engagee',etape='incertain' WHERE id=?",
                (ref.id,),
            )
        try:
            reponse = self.transport.appeler(cle, m, plan.fin, self.horloge)
        except Expiration:
            with j.store.transaction() as db:
                p = db.execute(
                    "SELECT * FROM pr_parcours WHERE id=?", (ref.id,)
                ).fetchone()
                bloque = p["retire"] or opposition(db, p["personne"], p["cible"])
                a = tentative(db, t)
                if a["resultat"] and resultat(a).issue in ("accepte", "refuse"):
                    return resultat(a)
                return enregistrer(
                    db,
                    t,
                    "bloque" if bloque else "attente",
                    "Plage expirée sans appel",
                    cloture=True,
                )
        return confirmer(j, t, reponse)

    @staticmethod
    def _incertain(a):
        return SenderResult(
            tentative_id=a["id"],
            issue="incertain",
            motif="Engagement journalisé",
            suite="rapprocher",
            soumission_engagee=True,
            date_tentative=a["instant"],
            reference_fournisseur=None,
            confirmation_fournisseur=None,
            origine_refus=None,
            code_erreur=None,
        )
