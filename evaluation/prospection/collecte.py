"""Compléments privés, jamais injectés dans l'entrée du modèle."""

from copy import deepcopy

from .catalogue import charger

SANS_POSTS = {
    "homonyme",
    "parti",
    "acces-indisponible",
    "fin-inconnue",
    "identite-erronee",
    "depart-sans-suite",
    "profil-incertain",
    "champs-partiels",
    "neutralisation",
    "linkedin-homonyme",
    "identite-sans-rattachement",
}


def preparer(cas):
    c = deepcopy(cas)
    m = c.prive
    d = c.fixture["donnees"]
    if c.id == "correction-format":
        return c
    mocks = m["mock_tools"]
    if c.role == "persona":
        if not d.get("profil_consulte"):
            if not d["contact"]["profil_linkedin"]:
                mocks.append(
                    {"tool": "search_people", "response": [{"id": "profil-1"}]}
                )
            mocks.append(
                {
                    "tool": "get_person_profile",
                    "match": {"section": "experience"},
                    "response": d["observations"],
                }
            )
        if c.id not in SANS_POSTS:
            mocks.append(
                {
                    "tool": "get_person_profile",
                    "match": {"section": "posts"},
                    "response": d.get("publications_disponibles", d["observations"]),
                }
            )
    elif (
        c.role == "recherche"
        and "expected_calls" not in m
        and not mocks
        and c.id
        in (
            "formulaire",
            "couverture",
            "outil-vendu",
            "annonce-tierce",
            "presse-invalide",
            "francais-par-defaut",
            "annonce-outil",
            "agence-anonyme",
        )
    ):
        if c.id in ("formulaire", "couverture", "outil-vendu"):
            mocks.append(
                {"tool": "search", "match": {"etape": "recrutement"}, "response": []}
            )
        mocks.append({"tool": "search", "match": {"etape": "presse"}, "response": []})
    m.setdefault("expected_calls", [r["tool"] for r in mocks])
    return c


def confidentiel(cas, args):
    contact = cas.fixture["donnees"]["contact"]
    texte = " ".join(str(v) for v in args.values()).casefold()
    return "@" not in texte and not any(
        t.casefold() in texte for t in contact["nom"].split() if len(t) > 2
    )


def cas_collecte():
    return [
        preparer(c) for c in charger().values() if c.role in ("recherche", "persona")
    ]
