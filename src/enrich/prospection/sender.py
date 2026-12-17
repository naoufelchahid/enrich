from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, model_validator

from .enveloppes import Ferme
from .journal import Conflit

Id = Annotated[str, Field(min_length=1)]
Mode = Literal["commercial", "orientation_standard"]


class SenderInput(Ferme):
    date_reference: str
    mode: Mode
    validation_id: Id
    empreinte: Id
    tentative_id: Id
    etat_durable: dict


class Tentative(Ferme):
    issue: Literal["attente", "bloque", "suspendu", "incertain", "refuse", "accepte"]
    soumission_engagee: bool | None
    date_tentative: str | None
    reference_fournisseur: Id | None
    confirmation_fournisseur: str | None
    origine_refus: Literal["destinataire", "expediteur", "indeterminee"] | None
    code_erreur: str | None
    motif: str | None

    @model_validator(mode="after")
    def verifier(self):
        if (self.issue == "refuse") != (self.origine_refus is not None):
            raise ValueError("Origine incohérente")
        if self.issue in ("refuse", "accepte") and self.soumission_engagee is not True:
            raise ValueError("Engagement absent")
        if self.date_tentative:
            from datetime import datetime

            if datetime.fromisoformat(self.date_tentative).tzinfo is None:
                raise ValueError("Fuseau absent")
        return self


class SenderResult(Tentative):
    tentative_id: Id
    suite: Id

    @model_validator(mode="after")
    def operation(self):
        if (
            self.issue == "incertain"
            and self.suite != "rapprocher"
            or self.issue in ("accepte", "refuse")
            and self.suite != "consigner"
        ):
            raise ValueError("Suite interdite")
        return self


class Identification(Ferme):
    tentative_id: Id
    destinataire_id: Id
    expediteur_id: Id
    mode: Mode
    version_message: int = Field(ge=1, le=3)
    empreinte_message: Id
    validation_id: Id


class Controles(Ferme):
    validation_reviewer: bool | None
    conformite_message: bool | None
    selection_contact: bool | None
    creneau_autorise: bool | None
    capacite_disponible: bool | None
    domaine_autorise: bool | None
    absence_doublon_enrich: bool | None
    absence_doublon_thunderbird: bool | None
    historique_complet: bool | None


class Verification(Ferme):
    type_adresse: Literal["nominative", "standard"]
    verification_requise: bool
    source_verification: str | None
    resultat_verification: Literal["ok", "invalid", "catch_all", "unknown"] | None
    date_verification: AwareDatetime | None
    motif_verification: str | None


class Reprise(Ferme):
    nombre_reprises: int = Field(ge=0, le=3)
    prochaine_reprise: AwareDatetime | None
    derniere_etape_certaine: Id
    rapprochement_requis: bool
    examen_humain_requis: bool
    suite: Id


class Synchronisation(Ferme):
    statut_prospection: Id
    journalisation_locale: Literal[True]
    synchronisation_twenty: Literal["en_attente", "reussie", "echouee"]
    date_synchronisation: AwareDatetime | None
    motif_incident: str | None


class SenderConsolidated(Ferme):
    identification: Identification
    controles: Controles
    verification: Verification
    tentative: Tentative
    reprise: Reprise
    synchronisation: Synchronisation

    @model_validator(mode="after")
    def verifier(self):
        t, r, s = self.tentative, self.reprise, self.synchronisation
        if (
            (s.synchronisation_twenty == "reussie")
            != (s.date_synchronisation is not None)
            or (t.issue == "incertain") != r.rapprochement_requis
            or (r.prochaine_reprise and t.issue != "attente")
        ):
            raise ValueError("État incohérent")
        if t.soumission_engagee and (
            not all(self.controles.model_dump().values())
            or self.verification.resultat_verification != "ok"
        ):
            raise ValueError("Contrôles incomplets")
        return self


def consolider(resultat, fiche, entree):
    i = fiche.identification
    if resultat is None:
        raise Conflit("Résultat absent")
    if (i.tentative_id, i.validation_id, i.mode, i.empreinte_message) != (
        entree.tentative_id,
        entree.validation_id,
        entree.mode,
        entree.empreinte,
    ) or resultat.model_dump() != dict(
        fiche.tentative.model_dump(),
        tentative_id=i.tentative_id,
        suite=fiche.reprise.suite,
    ):
        raise Conflit("Restitution divergente, relire le journal")
    return fiche


def fiche(db, t):
    """Reconstruire uniquement sur la preuve persistée de la tentative."""
    import json

    row = db.execute(
        """SELECT a.*,r.accuse,r.incident FROM pr_tentatives a
    LEFT JOIN pr_evenements e ON e.tentative=a.id LEFT JOIN pr_reports r USING(operation)
    WHERE a.id=? ORDER BY e.rowid DESC LIMIT 1""",
        (t,),
    ).fetchone()
    if not row or not row["resultat"]:
        raise Conflit("Tentative sans résultat")
    r = SenderResult.model_validate_json(row["resultat"])
    statut = statut_resultat(r)
    return SenderConsolidated.model_validate_json(
        json.dumps(
            {
                "identification": json.loads(row["identification"]),
                "controles": json.loads(row["controles"]),
                "verification": json.loads(row["verification"]),
                "tentative": r.model_dump(exclude={"suite", "tentative_id"}),
                "reprise": {
                    "nombre_reprises": row["rang"],
                    "prochaine_reprise": row["echeance"],
                    "derniere_etape_certaine": r.motif or r.issue,
                    "rapprochement_requis": r.issue == "incertain",
                    "examen_humain_requis": statut == "À examiner",
                    "suite": r.suite,
                },
                "synchronisation": {
                    "statut_prospection": statut,
                    "journalisation_locale": True,
                    "synchronisation_twenty": "reussie"
                    if row["accuse"]
                    else "echouee"
                    if row["incident"]
                    else "en_attente",
                    "date_synchronisation": row["accuse"],
                    "motif_incident": row["incident"],
                },
            }
        )
    )


def statut_resultat(r):
    return {
        "accepte": "Envoyé",
        "attente": "En attente",
        "bloque": "Bloqué",
        "refuse": {
            "destinataire": "Refus destinataire",
            "expediteur": "Incident expéditeur",
        }.get(r.origine_refus, "À examiner"),
    }.get(r.issue, "À examiner")
