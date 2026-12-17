"""Contrats fermés pour les deux branches de collecte."""

from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, model_validator

from .enveloppes import Ferme

Texte = Annotated[str, Field(pattern=r"\S")]
Jour = Annotated[str, AfterValidator(lambda s: date.fromisoformat(s).isoformat())]
Url = Annotated[str, Field(pattern=r"^https?://[^/\s]+")]
Budget = Annotated[int, Field(ge=0, le=20)]
Refs = Annotated[list[Texte], Field(min_length=1)]


class Entreprise(Ferme):
    id: Texte
    raison_sociale: Texte
    ville: Texte | None
    site_web: Url | None
    activite_principale: Texte | None


class Contact(Ferme):
    id: Texte
    nom: Texte
    email_nominatif: Texte
    fonction_actuelle: Texte | None
    profil_linkedin: Url | None


class Piece(Ferme):
    id: Texte
    url: Url
    consultation: Jour
    type: Texte
    extrait: Texte


class Source(Piece):
    publication: Jour | None
    evenement: Jour | None
    portee: Literal["entreprise", "personne", "fonction"]
    fait: Texte | None = None
    observation: Texte | None = None

    @model_validator(mode="after")
    def provenance(self):
        if (self.type == "officiel") != bool(self.fait) or bool(self.fait) == bool(
            self.observation
        ):
            raise ValueError("Nature de preuve incohérente")
        return self


class Curseur(Ferme):
    etape: Texte
    requetes: list[Texte]
    urls: list[Url]
    budget_restant: Budget
    prochaine_operation: Texte


class Dossier(Ferme):
    date_reference: Jour
    entreprise: Entreprise
    contact: Contact
    observations: Texte | list[Piece]


class ResearchInput(Dossier):
    budget_restant: Budget
    quota: Literal["inconnu", "disponible", "epuise"]
    curseur_reprise: Curseur | None
    preuves_reutilisables: list[Piece]

    @model_validator(mode="after")
    def budget(self):
        if (
            self.curseur_reprise
            and self.curseur_reprise.budget_restant != self.budget_restant
        ):
            raise ValueError("Budget de reprise")
        return self


class Profil(Ferme):
    reference: Url
    date: Jour
    experience: Texte


class Post(Ferme):
    date: Jour
    texte: Texte


class PersonaInput(Dossier):
    profil_consulte: Profil | None = None
    publications_disponibles: list[Post] = Field(default_factory=list)
    identite_confirmee: bool | None = None
    employeur_confirme: Texte | None = None
    source_identite: Piece | None = None
    lectures: list[Texte] = Field(default_factory=list)


class Correction(Ferme):
    fiche: Literal["entreprise", "personne"]
    champ: Texte
    avant: Texte | None
    apres: Texte
    preuve: Texte
    motif: Texte


class Contradiction(Ferme):
    champ: Texte
    sources: Refs
    motif: Texte


class Valeur(Ferme):
    valeur: Texte
    qualification: Literal["fait_officiel", "indice", "hypothese"]
    sources: Refs


class Identite(Valeur):
    valeur: bool


class Hypothese(Valeur):
    qualification: Literal["hypothese"]
    tache_possible: Texte
    resultat_a_verifier: Texte
    decision_humaine: Texte
    a_confirmer: list[Texte]


class Couverture(Ferme):
    site: Texte
    recrutement: Texte
    presse: Texte
    complements: Texte


class Manque(Ferme):
    champ: Texte
    qualification: Literal["inconnue"]


class Branche(Ferme):
    contradictions: list[Contradiction]
    corrections_crm: list[Correction]

    @model_validator(mode="after")
    def references(self):
        ids = {s.id: s for s in self.sources}
        if len(ids) != len(self.sources) or any(
            c.preuve not in ids for c in self.corrections_crm
        ):
            raise ValueError("Source de correction")
        for v in self.__dict__.values():
            for x in v if isinstance(v, list) else [v]:
                if hasattr(x, "sources"):
                    if not set(x.sources) <= ids.keys():
                        raise ValueError("Source inconnue")
                    if getattr(x, "qualification", None) == "fait_officiel" and any(
                        ids[k].type != "officiel" for k in x.sources
                    ):
                        raise ValueError("Fait non officiel")
        return self


class ResearchResult(Branche):
    issue: Literal["terminee", "sans_resultat", "budget_atteint"] | None
    hypotheses: list[Hypothese]
    sources: list[Source]
    couverture_recherche: Couverture
    informations_manquantes: list[Manque]
    curseur_reprise: Curseur | None
    identite_confirmee: Identite | None

    @model_validator(mode="after")
    def interruption(self):
        if (self.issue is None) != bool(self.curseur_reprise):
            raise ValueError("Curseur incohérent")
        return self

    raison_sociale: Valeur | None
    site_web: Valeur | None
    ville: Valeur | None
    telephone: Valeur | None
    email_standard: Valeur | None
    activite_principale: Valeur | None
    activites_secondaires: list[Valeur]
    produits: list[Valeur]
    services: list[Valeur]
    typologie_clients: list[Valeur]
    marches_servis: list[Valeur]
    implantations: list[Valeur]
    positionnement: list[Valeur]
    avantages_concurrentiels: list[Valeur]
    organisation_visible: list[Valeur]
    processus_visibles: list[Valeur]
    canaux_commerciaux: list[Valeur]
    outils_identifies: list[Valeur]
    usages_ia_identifies: list[Valeur]
    initiatives_digitales: list[Valeur]
    recrutements: list[Valeur]
    actualites: list[Valeur]
    projets_developpement: list[Valeur]
    nouveaux_produits_services: list[Valeur]
    partenariats: list[Valeur]
    orientations_strategiques: list[Valeur]
    enjeux_potentiels: list[Valeur]
    processus_potentiels: list[Valeur]
    opportunites_consolidation: list[Valeur]
    opportunites_ia: list[Valeur]
    freins_identifies: list[Valeur]


class SourcePersona(Ferme):
    id: Texte
    origine: Texte
    reference: Texte
    date: Jour


class Observation(Ferme):
    observation: Texte
    sources: Refs


class Fait(Observation):
    champ: Texte


class Publication(Observation):
    date: Jour
    reference: Texte


class PistePersona(Ferme):
    id: Texte
    piste: Texte
    sources: Refs
    a_verifier: Texte


class PersonaResult(Branche):
    concordance_employeur: Literal["concordant", "inconnu", "different"]
    divergence: bool
    date_verification: Jour
    profil_linkedin: Url | None
    sources: list[SourcePersona]
    faits_confirmes: list[Fait]
    hypotheses: list[PistePersona]
    publications_analysees: list[Publication] = Field(max_length=5)
    acces: Literal["disponible", "indisponible", "ambigu", "partiel", "consulte"]
    publications: Literal[
        "consultees",
        "partielles",
        "indisponibles",
        "aucune_pertinente",
        "non_consultees",
    ]
    role_achat: Literal["decideur", "prescripteur", "utilisateur", "evaluateur"] | None
    niveau_discours_recommande: (
        Literal["strategique", "managerial", "fonctionnel", "technique"] | None
    )

    @model_validator(mode="after")
    def coherence(self):
        if self.divergence != (self.concordance_employeur == "different"):
            raise ValueError("Divergence")
        if self.acces in ("ambigu", "indisponible") and (
            self.profil_linkedin or self.corrections_crm
        ):
            raise ValueError("Profil sans preuve")
        if (self.publications != "non_consultees" or self.corrections_crm) and (
            self.concordance_employeur != "concordant" or not self.profil_linkedin
        ):
            raise ValueError("Rattachement absent")
        if self.publications_analysees and self.publications not in (
            "partielles",
            "consultees",
        ):
            raise ValueError("Posts interdits")
        if not self.fonction_actuelle and (
            self.hypotheses or self.publications_analysees
        ):
            raise ValueError("Fonction absente")
        if self.divergence:
            permis = {
                "nom_complet",
                "entreprise_actuelle",
                "profil_linkedin",
                "date_verification",
                "concordance_employeur",
                "divergence",
                "acces",
                "publications",
                "sources",
                "faits_confirmes",
                "limites_analyse",
                "informations_manquantes",
                "contradictions",
            }
            if any(v for k, v in self.__dict__.items() if k not in permis):
                raise ValueError("Départ non neutralisé")
        refs = {h.id for h in self.hypotheses}
        for k in [
            "priorites_probables",
            "objectifs_potentiels",
            "contraintes_potentielles",
            "freins_adoption_ia",
            "criteres_decision",
            "indicateurs_potentiels",
            "sensibilite_commerciale",
        ]:
            if not set(getattr(self, k)) <= refs:
                raise ValueError("Hypothèse inconnue")
        return self

    nom_complet: Texte | None
    fonction_actuelle: Texte | None
    entreprise_actuelle: Texte | None
    anciennete_poste: Texte | None
    anciennete_entreprise: Texte | None
    niveau_hierarchique: Texte | None
    experiences_precedentes: list[Texte]
    secteurs_experience: list[Texte]
    domaines_expertise: list[Texte]
    competences_metier: list[Texte]
    evolution_professionnelle: Texte | None
    formation: list[Texte]
    experience_transformation_digitale: list[Texte]
    responsabilites: list[Texte]
    perimetre_fonctionnel: Texte | None
    processus_supervises: list[Texte]
    equipes_supervisees: list[Texte]
    responsabilite_budgetaire: Texte | None
    indicateurs_documentes: list[Texte]
    thematiques_recurrentes: list[Texte]
    centres_interet_professionnels: list[Texte]
    priorites_exprimees: list[Texte]
    problematiques_evoquees: list[Texte]
    initiatives_partagees: list[Texte]
    vocabulaire_metier: list[Texte]
    registre_communication: Texte | None
    usages_ia_declares: list[Texte]
    outils_ia_mentionnes: list[Texte]
    projets_ia_identifies: list[Texte]
    benefices_ia_evoques: list[Texte]
    reserves_ia_exprimees: list[Texte]
    interet_consolidation_donnees: list[Texte]
    interet_automatisation: list[Texte]
    priorites_probables: list[Texte]
    objectifs_potentiels: list[Texte]
    contraintes_potentielles: list[Texte]
    freins_adoption_ia: list[Texte]
    criteres_decision: list[Texte]
    indicateurs_potentiels: list[Texte]
    sensibilite_commerciale: list[Texte]
    informations_manquantes: list[Texte]
    limites_analyse: list[Texte]
