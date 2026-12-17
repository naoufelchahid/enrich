"""Jours ISO (lundi = 1), heures locales, fin exclusive."""

from datetime import datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, model_validator

from .enveloppes import Ferme
from .journal import Conflit


class Plage(Ferme):
    debut: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    fin: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class Plan(Ferme):
    operation: str = Field(pattern=r"^[a-zA-Z0-9_-]+$")
    version: int = Field(ge=0)
    expediteur: str = ""
    fuseau: str = ""
    jours: list[int] = Field(default_factory=list)
    plages: list[Plage] = Field(default_factory=list)
    plafond: int = Field(ge=0, default=0)

    @model_validator(mode="after")
    def verifier(self):
        if self.fuseau:
            try:
                ZoneInfo(self.fuseau)
            except ZoneInfoNotFoundError as e:
                raise ValueError("Fuseau inconnu") from e
        if len(set(self.jours)) != len(self.jours) or any(
            not 1 <= j <= 7 for j in self.jours
        ):
            raise ValueError("Jour ISO invalide")
        fin = ""
        for p in sorted(self.plages, key=lambda p: p.debut):
            if p.debut < fin or p.fin <= p.debut:
                raise ValueError("Plages invalides")
            fin = p.fin
        return self

    def vue(self):
        champs = [
            k
            for k in ("expediteur", "fuseau", "jours", "plages")
            if not getattr(self, k)
        ]
        if not self.expediteur.strip() and "expediteur" not in champs:
            champs.append("expediteur")
        return dict(
            self.model_dump(exclude={"operation"}),
            manquants=champs,
            actif=not champs and self.plafond > 0,
        )


def lire_plan(db, espace):
    row = db.execute(
        "SELECT contenu FROM pr_plans WHERE espace=?", (espace,)
    ).fetchone()
    return (
        Plan.model_validate_json(row[0])
        if row
        else Plan(operation="initial", version=0)
    )


def enregistrer(db, espace, plan):
    if lire_plan(db, espace).version != plan.version:
        raise Conflit("Version du plan")
    nouveau = plan.model_copy(update={"version": plan.version + 1})
    db.execute(
        "INSERT OR REPLACE INTO pr_plans VALUES(?,?)",
        (espace, nouveau.model_dump_json()),
    )
    return nouveau.vue()


def creneau(plan, instant):
    if instant.tzinfo is None:
        raise ValueError("Horloge sans fuseau")
    if not plan.vue()["actif"]:
        return None
    local = instant.astimezone(ZoneInfo(plan.fuseau))
    if local.isoweekday() in plan.jours:
        for p in plan.plages:
            a, b = (
                datetime.combine(local.date(), time.fromisoformat(x), local.tzinfo)
                for x in (p.debut, p.fin)
            )
            if a <= local < b:
                return a, b
    return None
