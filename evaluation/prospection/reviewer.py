from .catalogue import charger


def cas_reviewer():
    return [c for c in charger().values() if c.role == "reviewer"]


def comparer(verdicts):
    return (
        verdicts.get("capacite-decision") == "accepted"
        and verdicts.get("capacite-synthese") == "rejected"
    )


def verifier(cas, r):
    d = cas.fixture["donnees"]
    if cas.id == "correction-format":
        return
    for k in (
        "destinataire_id",
        "version",
        "mode",
        "empreinte",
        "version_prompt",
        "version_profil_commercial",
    ):
        if r[k] != d[k]:
            raise ValueError("Identification de revue")
    if r["verdict"] == "accepted" and not all(d["controles"].values()):
        raise ValueError("Contrôles incomplets")
    corrections = r["corrections"]
    if len({(c["passage"], c["faiblesse"]) for c in corrections}) != len(corrections):
        raise ValueError("Observation répétée")
