"""Préparation privée des lectures à l'aveugle."""

from .catalogue import charger


def cas_writer():
    return [c for c in charger().values() if c.role == "writer"]


def masquer(resultat):
    corps = resultat["email"]["corps"].rstrip()
    demande = resultat["structure_commerciale"]["appel_action"]
    if (
        not demande.endswith("?")
        or not corps.endswith(demande)
        or corps.count("?") != 1
    ):
        raise ValueError("Demande ambiguë")
    return corps[: -len(demande)].rstrip()


def verifier(cas, r):
    d = cas.fixture["donnees"]
    if cas.id == "correction-format":
        return
    b = d.get("brief_commercial")
    if not masquer(r) or r["email"]["destinataire_id"] != d["destinataire_id"]:
        raise ValueError("Corps ou cible")
    if b and b["niveau_personnalisation"] == "A":
        ref = b["directives"]["fait_personnalisation"]["source"]
        if ref not in r["personnalisation"]["preuves_utilisees"] or not any(
            s["id"] == ref and s["type"] == "officiel" for s in d["sources"]
        ):
            raise ValueError("Preuve officielle")
    if not b and r["email"]["mode"] != "orientation_standard":
        raise ValueError("Offre interdite")
    t = r["tracabilite"]
    corrections = r["corrections"]
    if (
        t["version_prompt"],
        t["version_profil_commercial"],
        r["email"]["mode"],
        corrections["version"],
    ) != (d["version_prompt"], d["version_profil_commercial"], d["mode"], d["version"]):
        raise ValueError("Version ou mode incorrect")
    if len(corrections["corrections_appliquees"]) != len(d.get("observations", [])):
        raise ValueError("Observations incomplètes")
    if b and (
        t["angle_retenu"],
        t["variante_utilisee"],
        r["personnalisation"]["niveau_personnalisation"],
    ) != (b["angle_retenu"], b["variante_retenue"], b["niveau_personnalisation"]):
        raise ValueError("Brief altéré")
