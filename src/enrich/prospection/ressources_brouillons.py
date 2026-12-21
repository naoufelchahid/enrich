"""Contrats et ressources versionnées du parcours de rédaction de brouillons."""

import json
import subprocess
from typing import Literal

from pydantic import Field, model_validator

from .enveloppes import Ferme, Sortie
from .outils_brouillons import mission

DOSSIER = "specs/003-prospection-ia/brouillons"
RoleBrouillon = Literal["recherche", "identification", "decision", "writer", "reviewer"]


class EntreeBrouillon(Ferme):
    parcours_id: str = Field(min_length=1)
    revision: int = Field(gt=0)
    role: RoleBrouillon
    donnees: dict


class Recherche(Ferme):
    faits: list[str]
    incertitudes: list[str]


class RechercheEffectif(Recherche):
    effectif_min: int | None = None
    effectif_max: int | None = None
    source_effectif: str | None = None


class Identification(Ferme):
    fonction: str | None
    civilite: Literal["Madame", "Monsieur"] | None = None
    preuve_civilite: str | None = None
    source: str | None = Field(default=None, max_length=2048)


class DecisionEditoriale(Ferme):
    axe: Literal["formation", "transformation", "collectif"]
    pattern: str = Field(pattern="^(?:P[1-4]|[MG][1-5])$")
    secteur: str = Field(max_length=100)
    ligne_directrice: str = Field(pattern="^[FTS][1-5]$")
    intention: str = Field(min_length=1, max_length=280)
    justification: str = Field(min_length=1, max_length=240)


class Texte(Ferme):
    objet: str
    paragraphe_2: str


class Relecture(Ferme):
    accepte: bool
    observations: list[str]


class SortieBrouillon[T: Ferme](Sortie[T]):
    role: RoleBrouillon

    @model_validator(mode="before")
    @classmethod
    def normaliser_source_identification(cls, data):
        # Compatibilité avec la réponse observée avant clarification du prompt.
        if (
            isinstance(data, dict)
            and data.get("role") == "identification"
            and data.get("etat") == "ok"
            and "source" in data
            and isinstance(data.get("resultat"), dict)
        ):
            data = data.copy()
            source = data.pop("source")
            resultat = data["resultat"]
            if "source" in resultat and resultat["source"] != source:
                raise ValueError("Sources d’identification contradictoires")
            data["resultat"] = {**resultat, "source": source}
        return data


RESULTATS = {
    "recherche": Recherche,
    "identification": Identification,
    "decision": DecisionEditoriale,
    "writer": Texte,
    "reviewer": Relecture,
}

AXES = {"petite": "formation", "moyenne": "transformation", "grande": "collectif"}
LIGNES = {"formation": "F", "transformation": "T", "collectif": "S"}
PREFIXES = {"formation": "P", "transformation": "M", "collectif": "G"}


def version(repo):
    return subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "--verify", "HEAD^{commit}"], text=True
    ).strip()


def piece(repo, commit, nom):
    texte = (
        subprocess.check_output(
            ["git", "-C", str(repo), "cat-file", "blob", f"{commit}:{DOSSIER}/{nom}.md"]
        )
        .decode()
        .strip()
    )
    if not texte:
        raise ValueError(f"Ressource vide : {nom}")
    return texte


def bibliotheque(repo, commit):
    catalogue = {}
    for prefixe in PREFIXES.values():
        for n in range(1, 5 if prefixe == "P" else 6):
            code = f"{prefixe}{n}"
            signal, objet, p1, p3, p4 = piece(repo, commit, f"patterns/{code}").split(
                "\n\n"
            )
            catalogue[code] = {"signal": signal, "objet": objet, "p1": p1, "p3": p3, "p4": p4}
    return catalogue


def instructions_brouillons(repo, approche=None, *, commit=None, fixe=False):
    commit = commit or version(repo)
    commun = piece(repo, commit, "commun")
    instructions = {}
    for role, modele in RESULTATS.items():
        if fixe and role == "writer":
            continue
        if fixe and role == "decision":
            from .catalogue_fixe import Choix
            modele = Choix
        nom = role + "_fixe" if fixe and role in ("decision", "reviewer") else role
        blocs = [
            f"Ressources Enrich du rôle {role}, commit {commit}.",
            commun,
            piece(repo, commit, nom),
        ]
        if role == "recherche" and approche == "inconnue":
            blocs.append(piece(repo, commit, "effectif"))
            modele = RechercheEffectif
        if role == "writer":
            blocs.append(piece(repo, commit, "skills/humanizer/SKILL"))
        if role != "recherche":
            blocs.append(mission(role))
        projection = modele.model_json_schema()["properties"]
        for champ in projection.values():
            champ.pop("title", None)
        blocs.append(
            "Champs de resultat si ok, aucun autre champ. "
            + json.dumps(projection, ensure_ascii=False, separators=(",", ":"))
        )
        instructions[role] = "\n".join(blocs)
    return instructions


class ExamenCommercial(ValueError):
    """Aucun texte sûr pour cette fiche."""


class IdentiteAVerifier(ValueError):
    """La fiche seule nécessite un examen humain."""


class RevueInterrompue(ValueError):
    """Motif de suspension de la relecture destiné à Twenty."""


def extraire_resultat(
    raw, parcours_id, role, *, avec_effectif=False, lecture_epuisee=False, fixe=False
):
    if role == "reviewer":
        enveloppe = SortieBrouillon[dict].model_validate_json(raw)
        if enveloppe.etat != "ok" and enveloppe.resultat == {}:
            enveloppe.resultat = None
        reponse = SortieBrouillon[Relecture].model_validate(enveloppe.model_dump())
    else:
        modele = (
            RechercheEffectif
            if role == "recherche" and avec_effectif
            else RESULTATS[role]
        )
        if fixe and role == "decision":
            from .catalogue_fixe import Choix
            modele = Choix
        reponse = SortieBrouillon[modele].model_validate_json(raw)
    if (reponse.parcours_id, reponse.revision, reponse.role) != (parcours_id, 1, role):
        raise ValueError(f"Réponse hors parcours pour {role}")
    if role == "identification" and lecture_epuisee:
        raise IdentiteAVerifier(
            "Examen humain · Profil LinkedIn inaccessible après trois tentatives. "
            "Vérifiez le profil avant de reprendre ce contact."
        )
    if role == "identification" and reponse.etat != "ok":
        if reponse.etat == "examen" and reponse.resultat is None:
            raise IdentiteAVerifier(
                "Examen humain · Vérifiez l’identité, l’entreprise et le poste "
                "actuels dans Twenty et LinkedIn avant toute prospection."
            )
        raise RevueInterrompue(
            f"Identification · {reponse.etat} · Vérifiez la lecture du profil "
            "avant de reprendre."
        )
    if (
        role in ("decision", "writer", "recherche", "reviewer")
        and reponse.etat == "examen"
    ):
        raise ExamenCommercial(
            f"Examen humain · {role} · Vérifiez les faits et la pertinence du modèle."
        )
    if role == "reviewer" and reponse.etat != "ok":
        motif = " ".join(reponse.motif.split())[:400]
        raise RevueInterrompue(f"Relecture · {reponse.etat} · {motif}")
    if reponse.etat in ("attente", "panne"):
        raise RevueInterrompue(
            f"{role} · {reponse.etat} · Vérifiez la disponibilité du service avant de reprendre."
        )
    if reponse.etat != "ok" or not reponse.resultat:
        raise ValueError(f"Arrêt de {role} : {reponse.etat}")
    return reponse.resultat.model_dump()
