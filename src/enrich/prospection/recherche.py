"""Requêtes marocaines. Le plan du site ou sa navigation fournit les pages."""

from datetime import date, timedelta

PAGES = [
    "contact",
    "presentation",
    "produits",
    "offres",
    "references",
    "actualites",
    "carrieres",
]
ETAPES = {
    "recrutement": ("recrutement", "Morocco hiring", "rekrute.com,dreamjob.ma"),
    "presse": ("", "Morocco", "leseco.ma,moroccoworldnews.com"),
    "salons": ("exposants", "exhibitor Morocco", None),
    "appels": ("résultat attribution", "award", "marchespublics.gov.ma"),
    "partenaires": ("retour d’expérience", "customer story", None),
    "federations": ("adhérent", "member", None),
}


def programme(nom, ville, pages, *, piste=False, langue="fr", urls=(), terminees=()):
    if langue not in ("fr", "en"):
        raise ValueError("Langue")
    vues = set(urls)
    operations = []
    for k in PAGES:
        url = pages.get(k)
        if url and url not in vues and k not in terminees:
            operations.append((k, "fetch_content", {"url": url}))
            vues.add(url)
    for k, (fr, en, domaines) in ETAPES.items():
        if piste and k not in ("recrutement", "presse"):
            break
        if k in terminees:
            continue
        args = {
            "query": f'"{nom}" {ville or ""} {fr if langue == "fr" else en}'.strip(),
            "purpose": f"Examiner {k} pour cette entreprise au Maroc",
            "location": "MA",
            "language": langue,
            "domain_type": "news" if k == "presse" else "web",
        }
        if domaines:
            args["include_domains"] = domaines
        operations.append((k, "search", args))
    return operations


def reutilisable(portee, nature, consultation, publication, jour):
    if portee != "entreprise" or consultation > jour:
        return False
    if nature == "officiel":
        return jour - consultation <= timedelta(days=30)
    if not publication or publication > jour:
        return False
    if nature == "recrutement":
        return jour - publication <= timedelta(days=90)
    try:
        limite = publication.replace(year=publication.year + 1)
    except ValueError:
        limite = publication.replace(year=publication.year + 1, day=28)
    return jour <= limite


def reprise(entree, pages, **options):
    c = entree.curseur_reprise
    if not entree.budget_restant:
        return "budget_atteint", []
    if entree.quota != "disponible":
        return "attente", []
    if c and c.prochaine_operation.startswith("https://"):
        return "reprise", [(c.etape, "fetch_content", {"url": c.prochaine_operation})]
    ops = programme(
        entree.entreprise.raison_sociale,
        entree.entreprise.ville,
        pages,
        urls=c.urls if c else (),
        **options,
    )
    if c and c.etape in ETAPES:
        ops = ops[next((i for i, o in enumerate(ops) if o[0] == c.etape), len(ops)) :]
    return "reprise", ops[: entree.budget_restant]


def cache_entreprise(entree, pieces):
    """Ne partager ni observations de fonction, ni extraits attribués à une personne."""
    jour = date.fromisoformat(entree.date_reference)
    return [
        p
        for p in pieces
        if p["entreprise"] == entree.entreprise.id
        and not p.get("personne")
        and reutilisable(
            p["portee"],
            p["type"],
            date.fromisoformat(p["consultation"]),
            date.fromisoformat(p["publication"]) if p.get("publication") else None,
            jour,
        )
    ]
