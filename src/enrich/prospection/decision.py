from typing import Annotated, Literal

from pydantic import Field, RootModel, model_validator

from .classement import ANGLES, classer_angles
from .collecte import Ferme, Jour, Piece, Refs, Texte

Angle = Literal["capacite", "ventes", "charges", "valeur"]
Niveau = Literal["A", "B", "C"]
Axe = Annotated[int, Field(ge=0, le=2)]


class Piste(Ferme):
    angle: Angle
    tache: Texte
    conditions: list[Texte]


class DecisionInput(Ferme):
    date_reference: Jour
    mode: Literal["commercial", "orientation_standard"]
    version_profil_commercial: Texte | None
    activite: Texte | None
    fonction: Texte | None
    sources: list[Piece]
    observations: Texte
    nom_recherche: Texte | None = None
    pistes: list[Piste] = Field(default_factory=list)
    contraintes: list[Texte] = Field(default_factory=list)
    inconnues: list[Texte] = Field(default_factory=list)
    outils_identifies: list[Texte] = Field(default_factory=list)
    publications_analysees: list[Texte] = Field(default_factory=list)

    @model_validator(mode="after")
    def mode_valide(self):
        if self.mode == "orientation_standard" and (
            self.fonction
            or self.pistes
            or self.publications_analysees
            or self.outils_identifies
        ):
            raise ValueError("Portrait interdit")
        return self


class Orientation(Ferme):
    issue: Literal["orientation"]
    nom_recherche: Texte
    sujet_metier: Texte
    references_sources: Refs
    version_profil_commercial: Texte


class Evaluation(Ferme):
    angle: Angle
    intitule: Texte
    variante: Texte | None
    processus_envisage: Texte | None
    enjeu_metier: Texte | None
    pertinence_poste: Literal["pertinente", "inconnue", "incompatible"] | None
    besoin_ia: Literal["documente", "inconnu", "deja_couvert", "incompatible"] | None
    appui: Axe | None
    lien: Axe | None
    score_total: int | None
    justification_appui: Texte | None
    justification_lien: Texte | None
    hypotheses_indispensables: list[Texte]
    preuves: list[Texte]
    admissible: bool
    motif_exclusion: Texte | None

    @model_validator(mode="after")
    def calcul(self):
        if self.appui is None or self.lien is None:
            if (
                any(n is not None for n in (self.appui, self.lien, self.score_total))
                or self.admissible
            ):
                raise ValueError("Notes incomplètes")
        else:
            valide = (
                min(self.appui, self.lien) > 0
                and self.pertinence_poste != "incompatible"
                and self.besoin_ia not in ("incompatible", "deja_couvert")
            )
            if (
                self.score_total != self.appui + self.lien
                or self.admissible != valide
                or not (
                    self.justification_appui
                    and self.justification_lien
                    and self.processus_envisage
                )
            ):
                raise ValueError("Calcul incohérent")
        if self.admissible == bool(self.motif_exclusion):
            raise ValueError("Motif d'exclusion")
        return self

    def candidat(self):
        return {
            "angle": self.angle,
            "tache": self.processus_envisage,
            "appui": self.appui,
            "lien": self.lien,
            "pertinence_poste": self.pertinence_poste,
            "besoin_ia": self.besoin_ia,
            "hypotheses": self.hypotheses_indispensables,
        }


class Contexte(Ferme):
    synthese_entreprise: Texte | None
    synthese_destinataire: Texte | None
    faits_determinants: list[Texte]
    indices_determinants: list[Texte]
    hypotheses: list[Texte]
    informations_manquantes: list[Texte]
    niveau_personnalisation: Niveau | None
    justification_niveau: Texte | None


class Choix(Ferme):
    angle_retenu: Angle
    variante_retenue: Texte
    score_retenu: int
    angles_finalistes: list[Angle]
    methode_departage: Literal["score_total", "hypotheses_indispensables", "empreinte"]
    justification_selection: Texte
    benefice_principal: Texte
    enjeu_dirigeant: Texte | None


class Trace(Ferme):
    version_profil_commercial: Texte
    version_regles_notation: Texte
    references_sources: list[Texte]
    issue: Literal["exploitable", "inexploitable"]
    motif_decision: Texte


class Dossier(Ferme):
    contexte: Contexte
    evaluations: list[Evaluation] = Field(min_length=4, max_length=4)
    decision: Choix | None
    tracabilite: Trace


class Fait(Ferme):
    fait: Texte
    source: Texte


class Proposition(Ferme):
    processus_metier: Texte
    point_depart: Texte
    aboutissement: Texte
    continuite_processus: Texte
    donnees_a_consolider: Texte
    methode_consolidation: Texte
    valeur_consolidation: Texte
    contribution_agent_ia: Texte
    regles_metier: Texte
    decision_humaine: Texte
    resultat_attendu: Texte
    indicateur_potentiel: Texte | None
    proposition_valeur: Texte


class Directives(Ferme):
    orientation_discours: Texte
    niveau_discours: Texte | None
    element_accroche: Texte | None
    fait_personnalisation: Fait | None
    vocabulaire_recommande: list[Texte]
    frein_a_considerer: Texte | None
    message_central: Texte
    type_appel_action: Literal["presentation", "echange", "pertinence", "orientation"]
    points_a_eviter: list[Texte]


class Brief(Ferme):
    angle_retenu: Angle
    variante_retenue: Texte
    benefice_principal: Texte
    niveau_personnalisation: Niveau
    proposition: Proposition
    directives: Directives


class Commercial(Ferme):
    dossier_justification: Dossier
    brief_commercial: Brief | None

    @model_validator(mode="after")
    def coherence(self):
        j = self.dossier_justification
        b = self.brief_commercial
        d = j.decision
        if {e.angle for e in j.evaluations} != set(ANGLES):
            raise ValueError("Quatre angles distincts requis")
        if j.tracabilite.issue == "inexploitable":
            if d or b or any(e.admissible for e in j.evaluations):
                raise ValueError("Décision inexploitable")
            return self
        if (
            not d
            or not b
            or (
                d.angle_retenu,
                d.variante_retenue,
                d.benefice_principal,
                j.contexte.niveau_personnalisation,
            )
            != (
                b.angle_retenu,
                b.variante_retenue,
                b.benefice_principal,
                b.niveau_personnalisation,
            )
        ):
            raise ValueError("Brief incohérent")
        appels = {
            "A": ("presentation", "echange"),
            "B": ("pertinence",),
            "C": ("orientation",),
        }
        if b.directives.type_appel_action not in appels[
            b.niveau_personnalisation
        ] or bool(b.directives.fait_personnalisation) != (
            b.niveau_personnalisation == "A"
        ):
            raise ValueError("Niveau incohérent")
        return self


class DecisionResult(RootModel[Orientation | Commercial]):
    pass


def verifier_decision(
    parcours_id, entree, resultat, *, regles="FR-012-v1", candidats=None
):
    r = resultat.root
    sources = {s.id: s for s in entree.sources}
    orientation = isinstance(r, Orientation)
    if orientation != (entree.mode == "orientation_standard"):
        raise ValueError("Mode")
    trace = r if orientation else r.dossier_justification.tracabilite
    if (
        not set(trace.references_sources) <= sources.keys()
        or trace.version_profil_commercial != entree.version_profil_commercial
    ):
        raise ValueError("Traçabilité")
    if orientation:
        texte = " ".join(sources[k].extrait for k in r.references_sources).casefold()
        if (
            r.nom_recherche != entree.nom_recherche
            or r.nom_recherche.casefold() not in texte
            or r.sujet_metier.casefold() not in texte
        ):
            raise ValueError("Orientation sans preuve")
        return r.model_dump()
    j = r.dossier_justification
    if trace.version_regles_notation != regles or any(
        not set(e.preuves) <= set(trace.references_sources) for e in j.evaluations
    ):
        raise ValueError("Pièces du calcul")
    if not j.decision:
        return None
    d = j.decision
    calcul = classer_angles(
        candidats
        if candidats is not None
        else [e.candidat() for e in j.evaluations if e.appui is not None],
        parcours_id=parcours_id,
    )
    g = calcul["gagnant"]
    ev = next(e for e in j.evaluations if e.angle == d.angle_retenu)
    if (
        not g
        or not ev.admissible
        or (
            g["angle"],
            g["score"],
            calcul["finalistes"],
            calcul["methode"],
            ev.variante,
        )
        != (
            d.angle_retenu,
            d.score_retenu,
            sorted(d.angles_finalistes),
            d.methode_departage,
            d.variante_retenue,
        )
    ):
        raise ValueError("Classement discordant")
    b = r.brief_commercial
    fait = b.directives.fait_personnalisation
    if bool(entree.fonction) == (b.niveau_personnalisation == "C") or (
        fait
        and (
            fait.source not in trace.references_sources
            or sources[fait.source].type != "officiel"
        )
    ):
        raise ValueError("Personnalisation sans preuve")
    return b.model_dump()
