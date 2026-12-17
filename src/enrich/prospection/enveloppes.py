from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Ferme(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


Role = Literal["recherche", "persona", "angle", "writer", "reviewer", "sender"]


class Identite(Ferme):
    parcours_id: str = Field(min_length=1)
    revision: int = Field(gt=0)
    role: Role


class Entree[T: Ferme](Identite):
    donnees: T


class Sortie[T: Ferme](Identite):
    etat: Literal["ok", "examen", "attente", "panne"]
    motif: str | None
    resultat: T | None

    @model_validator(mode="after")
    def coherent(self):
        if self.etat != "ok" and not (self.motif or "").strip():
            raise ValueError("Motif obligatoire")
        if self.etat == "ok" and self.resultat is None:
            raise ValueError("Résultat manquant")
        return self
