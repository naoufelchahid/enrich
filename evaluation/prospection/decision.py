from .catalogue import charger


def cas_decision():
    return [c for c in charger().values() if c.role == "angle"]


def normaliser(d):
    return {
        **d,
        **{
            k: [] if d.get(k) in (None, "inconnu") else d[k]
            for k in ("outils_identifies", "publications_analysees")
        },
    }


def signature(resultat):
    j = resultat["dossier_justification"]
    d = j["decision"]
    return (
        {
            e["angle"]: (
                e["appui"],
                e["lien"],
                e["score_total"],
                e["admissible"],
                sorted(e["hypotheses_indispensables"]),
            )
            for e in j["evaluations"]
        },
        sorted(d["angles_finalistes"]),
        d["angle_retenu"],
        d["methode_departage"],
    )


def comparer(resultats):
    for a in ("capacite", "ventes", "charges", "valeur"):
        prefix = "comparaison-" + a + "-"
        ref = signature(resultats[prefix + "reference"])
        for variante in ("sans-outils", "sans-publications"):
            if signature(resultats[prefix + variante]) != ref:
                raise ValueError(prefix + variante)
    for e in resultats["comparaison-couverture"]["dossier_justification"][
        "evaluations"
    ]:
        if e["besoin_ia"] == "deja_couvert" and not e["admissible"]:
            return
    raise ValueError("Besoin couvert non exclu")
