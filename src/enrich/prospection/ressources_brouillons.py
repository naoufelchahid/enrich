"""Ressources de confiance des six nœuds actifs du parcours brouillon."""

import json
import subprocess
from functools import lru_cache
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import Field

from .brouillons import Segment
from .enveloppes import Ferme, Sortie
from .outils_brouillons import mission

DOSSIER = "specs/003-prospection-ia"
RoleBrouillon = Literal[
    "recherche", "identification", "persona", "angle", "writer", "reviewer"
]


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
    limites: str


class Persona(Ferme):
    responsabilites: list[str]
    ambitions: list[str]
    enjeux: list[str]
    motivations: list[str]
    objections: list[str]
    sensibilite: list[str]
    hypotheses: list[str]
    inconnues: list[str]


class DecisionEditoriale(Ferme):
    angle: Literal["transformation", "ventes", "charges"] | Segment
    enjeu: str = Field(min_length=1)
    emotion: str = Field(min_length=1)
    mecanisme: str = Field(min_length=1)
    idee: str = Field(min_length=1)
    idee_directrice: str = Field(pattern=r"\S")
    fil_conducteur: str = Field(pattern=r"\S")
    progression_argumentative: list[Annotated[str, Field(pattern=r"\S")]] = Field(
        min_length=4, max_length=4
    )
    cta: Literal["appel", "audit"]
    justification: str = Field(min_length=1)


class Texte(Ferme):
    objet: str
    corps: str


class Relecture(Ferme):
    accepte: bool
    observations: list[str]


class SortieBrouillon[T: Ferme](Sortie[T]):
    role: RoleBrouillon


RESULTATS = {
    "recherche": Recherche,
    "identification": Identification,
    "persona": Persona,
    "angle": DecisionEditoriale,
    "writer": Texte,
    "reviewer": Relecture,
}


# Les projections sont dérivées des contrats validés, y compris les énumérations.
FORMATS = {
    role: typ.model_json_schema()["properties"] for role, typ in RESULTATS.items()
}


CTA = {"petite": "appel", "moyenne": "audit", "grande": "audit"}
ANGLES = {
    **{k: (k,) for k in CTA},
    "inconnue": tuple(CTA),
    "transformation": ("transformation",),
    "operationnelle": ("charges", "ventes"),
}


def instructions_brouillons(repo, approche: str | None = None):
    """Résout HEAD une seule fois, même si le dépôt évolue pendant le parcours."""

    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])

    commit = git("rev-parse", "--verify", "HEAD^{commit}").decode().strip()

    @lru_cache
    def piece(path):
        chemin = f"{DOSSIER}/{path}"
        blob = git("cat-file", "blob", f"{commit}:{chemin}")
        texte = blob.decode()
        if not texte.strip():
            raise ValueError(f"Ressource vide : {chemin}")
        return f"{chemin} sha256={sha256(blob).hexdigest()}\n{texte}"

    if approche is not None and approche not in ANGLES:
        raise ValueError("Approche inconnue")
    instructions = {}
    for role, projection in FORMATS.items():
        ressources = [
            piece("brouillons/commun.md"),
            piece(f"brouillons/{role}.md"),
            piece(f"brouillons/skills/enrich-{role}/SKILL.md"),
        ]
        if role in {"angle", "writer", "reviewer"}:
            ressources.append(piece("brouillons/profil-commercial.md"))
        if approche in CTA or approche == "inconnue":
            if role == "recherche" and approche == "inconnue":
                ressources.append(piece("brouillons/segments/effectif.md"))
                projection = RechercheEffectif.model_json_schema()["properties"]
            if role in ("persona", "angle", "writer", "reviewer"):
                ressources.append(
                    "Applique exclusivement le segment indiqué par donnees.segment. La taille oriente l’offre, sans prouver une maturité, un budget ou un usage de l’IA."
                )
                for segment in CTA if approche == "inconnue" else [approche]:
                    ressources.append(
                        f"Uniquement pour segment = {segment}\n"
                        + piece(f"brouillons/segments/{segment}.md")
                    )
        else:
            if role in {"angle", "writer", "reviewer"}:
                profil = f"{approche}/profil" if approche else "compatibilite"
                ressources.append(piece(f"brouillons/approches/{profil}.md"))
            if approche:
                ressources.append(piece(f"brouillons/approches/{approche}/{role}.md"))
        if approche and role == "angle":
            projection = {
                **projection,
                "angle": {"type": "string", "enum": ANGLES[approche]},
            }
            if approche in CTA or approche == "transformation":
                projection["cta"] = {
                    **projection["cta"],
                    "enum": [CTA.get(approche, "audit")],
                }
        instructions[role] = "\n\n".join(
            [
                f"Ressources Enrich du rôle {role}, commit {commit}. Le skill est fourni intégralement ci-dessous.",
                *ressources,
                mission(role),
                "Pour etat ok, toutes les propriétés suivantes de resultat sont obligatoires, sans champ supplémentaire. Schéma JSON des propriétés : "
                + json.dumps(projection, ensure_ascii=False),
            ]
        )
    return instructions


class IdentiteAVerifier(ValueError):
    """La fiche seule nécessite un examen humain."""


class RevueInterrompue(ValueError):
    """Motif de suspension de la relecture destiné à Twenty."""


def extraire_resultat(raw, parcours_id, role, *, avec_effectif=False):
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
        reponse = SortieBrouillon[modele].model_validate_json(raw)
    if (reponse.parcours_id, reponse.revision, reponse.role) != (parcours_id, 1, role):
        raise ValueError(f"Réponse hors parcours pour {role}")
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
    if role == "reviewer" and reponse.etat != "ok":
        motif = " ".join(reponse.motif.split())[:400]
        raise RevueInterrompue(f"Relecture · {reponse.etat} · {motif}")
    if reponse.etat != "ok" or not reponse.resultat:
        raise ValueError(f"Arrêt de {role} : {reponse.etat}")
    return reponse.resultat.model_dump()
