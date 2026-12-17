"""Contrats fermés des deux lecteurs du dossier."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .collecte import Ferme, Jour, Piece, Texte
from .decision import Angle, Brief, Niveau, Orientation

Mode = Literal["commercial", "orientation_standard"]
Version = Annotated[int, Field(ge=1, le=3)]
Rang = Annotated[int, Field(gt=0)]


class Observation(Ferme):
    passage: Texte
    faiblesse: Texte
    consequence: Texte
    action: Texte


class Expediteur(Ferme):
    nom: Texte
    fonction: Texte


class Precedent(Ferme):
    version: Version
    destinataire_id: Texte
    objet: str
    corps: str
    angle_retenu: Angle | None


class IdentiteCRM(Ferme):
    id: Texte
    type: Literal["twenty"]
    nom: Texte


class Contexte(Ferme):
    date_reference: Jour
    destinataire_id: Texte
    mode: Mode
    version: Version
    version_profil_commercial: Texte
    version_prompt: Texte
    sources: list[Piece | IdentiteCRM]
    activite: Texte | None = None
    fonction: Texte | None = None
    brief_commercial: Brief | None = None
    orientation: Orientation | None = None
    indices_persona: list[Texte] = Field(default_factory=list)

    @model_validator(mode="after")
    def verifier_mode(self):
        b = self.brief_commercial
        if (self.mode == "commercial") != bool(b) or bool(b) == bool(self.orientation):
            raise ValueError("Brief ou orientation")
        if b:
            if not self.activite or bool(self.fonction) == (
                b.niveau_personnalisation == "C"
            ):
                raise ValueError("Niveau")
            if b.niveau_personnalisation == "A":
                f = b.directives.fait_personnalisation
                if not f or not any(
                    s.id == f.source and s.type == "officiel" for s in self.sources
                ):
                    raise ValueError("Preuve officielle absente")
        elif (
            self.orientation.version_profil_commercial != self.version_profil_commercial
            or not set(self.orientation.references_sources)
            <= {s.id for s in self.sources}
        ):
            raise ValueError("Orientation non étayée")
        return self


class WriterInput(Contexte):
    expediteur: Expediteur
    note_externe: Texte | None = None
    texte_precedent: Precedent | None = None
    observations: list[Observation] = Field(default_factory=list)

    @model_validator(mode="after")
    def precedent(self):
        p = self.texte_precedent
        if (
            (self.version > 1) != bool(p)
            or bool(p) != bool(self.observations)
            or (
                p
                and (
                    p.version != self.version - 1
                    or p.destinataire_id != self.destinataire_id
                )
            )
        ):
            raise ValueError("Précédent incohérent")
        return self


class Email(Ferme):
    destinataire_id: Texte
    objet: str
    corps: str
    langue: Literal["fr"]
    mode: Mode


class Structure(Ferme):
    accroche: Texte | None
    enjeu_metier: Texte | None
    processus_presente: Texte | None
    consolidation_donnees: Texte | None
    contribution_ia: Texte | None
    proposition_valeur: Texte | None
    benefice_mis_en_avant: Texte | None
    appel_action: Texte


class Personnalisation(Ferme):
    niveau_personnalisation: Niveau | None
    registre_utilise: Texte | None
    elements_personnalisation: list[Texte]
    preuves_utilisees: list[Texte]
    hypotheses_utilisees: list[Texte]


class Modification(Ferme):
    rang: Rang
    changement: Texte


class Corrections(Ferme):
    version: Version
    version_precedente: Version | None
    corrections_appliquees: list[Rang]
    modifications_effectuees: list[Modification]

    @model_validator(mode="after")
    def rangs(self):
        r = self.corrections_appliquees
        if (
            self.version_precedente != (self.version - 1 or None)
            or bool(r) != (self.version > 1)
            or sorted(r) != list(range(1, len(r) + 1))
            or sorted(r) != sorted(m.rang for m in self.modifications_effectuees)
        ):
            raise ValueError("Rangs de correction")
        return self


class Trace(Ferme):
    angle_retenu: Angle | None
    variante_utilisee: Texte | None
    version_profil_commercial: Texte
    version_prompt: Texte


class WriterResult(Ferme):
    email: Email
    structure_commerciale: Structure
    personnalisation: Personnalisation
    corrections: Corrections
    tracabilite: Trace

    @model_validator(mode="after")
    def structure(self):
        p = self.personnalisation
        commercial = self.email.mode == "commercial"
        valeurs = [
            *self.structure_commerciale.model_dump(exclude={"appel_action"}).values(),
            p.niveau_personnalisation,
            p.registre_utilise,
            self.tracabilite.angle_retenu,
            self.tracabilite.variante_utilisee,
        ]
        if any(bool(v) != commercial for v in valeurs) or (
            not commercial and p.hypotheses_utilisees
        ):
            raise ValueError("Structure incompatible")
        return self


class ReviewerInput(Contexte):
    empreinte: Texte
    email: Email
    controles: dict[Texte, bool]
    entreprise: Texte | None = None
    cible: Texte | None = None


class Critere(Ferme):
    evaluation: Literal["conforme", "non_conforme", "non_applicable", "indeterminable"]
    observation: Texte


class Constat(Ferme):
    passage: Texte
    preuves: list[Texte]


class Detail(Critere):
    constats: list[Constat]


class Destinataire(Ferme):
    pertinence_fonction: Critere
    comprehension_message: Critere
    enjeu_percu: Critere
    benefice_percu: Critere
    valeur_percue: Critere
    credibilite: Critere
    points_mefiance: Detail
    interet_poursuite: Critere


class Commerciale(Ferme):
    respect_positionnement: Critere
    coherence_angle: Critere
    portee_processus: Critere
    valorisation_donnees: Critere
    pertinence_ia: Critere
    unicite_benefice: Critere
    qualite_proposition_valeur: Critere
    coherence_appel_action: Critere


class Redaction(Ferme):
    affirmations_verifiees: Detail
    affirmations_non_justifiees: Detail
    hypotheses_mal_formulees: Detail
    respect_confidentialite: Critere
    respect_tonalite: Critere
    expressions_interdites: Detail
    qualite_redactionnelle: Critere
    conformite_personnalisation: Critere


class ReviewerResult(Ferme):
    destinataire_id: Texte
    version: Version
    empreinte: Texte
    mode: Mode
    niveau_personnalisation: Niveau | None
    angle_controle: Angle | None
    lecture_destinataire: Destinataire
    lecture_commerciale: Commerciale
    controle_redactionnel: Redaction
    verdict: Literal["accepted", "rejected", "examen"]
    motif: Texte
    points_forts: list[Texte]
    corrections: list[Observation]
    preuves: list[Texte]
    motif_examen_humain: Texte | None
    version_profil_commercial: Texte
    version_prompt: Texte

    @model_validator(mode="after")
    def justifier(self):
        if bool(self.corrections) != (self.verdict == "rejected") or bool(
            self.motif_examen_humain
        ) != (self.verdict == "examen"):
            raise ValueError("Verdict incohérent")
        commercial = self.mode == "commercial"
        if not (
            commercial
            and self.verdict == "examen"
            and self.niveau_personnalisation is None
            and self.angle_controle is None
        ) and any(
            bool(v) != commercial
            for v in (self.niveau_personnalisation, self.angle_controle)
        ):
            raise ValueError("Identification")
        for bloc in (
            self.lecture_destinataire,
            self.lecture_commerciale,
            self.controle_redactionnel,
        ):
            for nom, c in bloc:
                ignore = not commercial and (
                    bloc is self.lecture_commerciale
                    or nom == "conformite_personnalisation"
                )
                if ignore and c.evaluation != "non_applicable":
                    raise ValueError("Critère commercial en orientation")
                facultatif = bloc is self.lecture_destinataire and (
                    nom == "pertinence_fonction"
                    and self.niveau_personnalisation in ("C", None)
                    or not commercial
                    and nom
                    not in ("comprehension_message", "credibilite", "points_mefiance")
                )
                if self.verdict == "accepted" and (
                    c.evaluation == "non_conforme"
                    or not (ignore or facultatif)
                    and c.evaluation != "conforme"
                ):
                    raise ValueError("Contrôle non satisfait")
        return self
