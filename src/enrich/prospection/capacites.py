"""Courtage par session. L'inventaire effectif doit venir du runtime isolé."""

from dataclasses import dataclass

from .journal import Conflit, Journal, Reference, courant

OUTILS = {
    "recherche": {"search", "fetch_content"},
    "persona": {"search_people", "get_person_profile"},
    "angle": {"classer_angles"},
    "writer": set(),
    "reviewer": set(),
    "sender": {"depart_controle"},
}


@dataclass(frozen=True)
class Session:
    journal: Journal
    ref: Reference
    role: str
    outils: frozenset[str] | None
    correction: bool = False

    def __post_init__(self):
        if self.role not in OUTILS or self.outils is None:
            raise PermissionError("Isolation non établie")
        object.__setattr__(self, "outils", frozenset(self.outils))
        if not self.outils <= OUTILS[self.role] or (self.correction and self.outils):
            raise PermissionError("Outil interdit")
        self.verifier()

    def verifier(self):
        with self.journal.store.transaction() as db:
            try:
                row = courant(db, self.ref)
            except Conflit:
                # Un retrait tardif laisse le Sender consulter la tentative engagée.
                r = self.ref
                if (
                    self.role == "sender"
                    and db.execute(
                        """SELECT 1 FROM pr_parcours
                  WHERE id=? AND execution=? AND revision=? AND generation=? AND actif=1
                  AND retire=1 AND transmission IN ('engagee','incertain','accepte','refuse')""",
                        (r.id, r.execution, r.revision, r.generation),
                    ).fetchone()
                ):
                    return
                raise PermissionError("Session périmée") from None
            if row["etape"] == "examen" or (
                row["mode"] == "orientation_standard"
                and "classer_angles" in self.outils
            ):
                raise PermissionError("Session suspendue")

    def autoriser(self, outil, ref, role):
        if role != self.role or ref != self.ref or outil not in self.outils:
            raise PermissionError("Hors portée")
        self.verifier()
        return self.ref
