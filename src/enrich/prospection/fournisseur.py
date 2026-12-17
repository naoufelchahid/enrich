"""Un seul appel direct, aucune relance réseau implicite."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Confirmation:
    correlation: str
    issue: str
    reference: str | None
    motif: str
    origine: str | None = None
    code: str | None = None


class Expiration(Exception):
    pass


class Fournisseur:
    def __init__(self, lancer, chercher, garanties):
        if (
            garanties
            != {"direct", "sans_signature", "sans_retry", "correlation", "arbitrage"}
            or not callable(lancer)
            or not callable(chercher)
        ):
            raise PermissionError("Transport non qualifié")
        self.lancer, self.chercher = lancer, chercher
        self.horloge = None

    def appeler(self, cle, message, fin, horloge):
        if (self.horloge or horloge)() >= fin:
            raise Expiration
        try:
            return self.lancer(cle, message)
        except (OSError, ValueError, TypeError, RuntimeError):
            return None

    def rapprocher(self, cle):
        try:
            return self.chercher(cle)
        except (OSError, ValueError, TypeError, RuntimeError):
            return None
