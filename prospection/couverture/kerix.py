"""Collecte reprenable des pages Kerix et publication de la population figée."""

import json
from datetime import datetime, timezone

from .journal import initialiser, transaction_immediate


CHAMPS_FICHE = ("id", "nom", "ville", "activite", "fiche", "site")


def _texte(valeur):
    return isinstance(valeur, str) and bool(valeur.strip())


def _valider_page(page):
    if not isinstance(page, dict) or not isinstance(page.get("fiches"), list) or "suivante" not in page:
        raise ValueError("Page Kerix sans liste de fiches ou indication de fin")
    suivante = page["suivante"]
    if suivante is not None and type(suivante) is not int and not _texte(suivante):
        raise ValueError("Curseur de page Kerix invalide")
    if isinstance(suivante, str):
        try:
            suivante.encode("utf-8", errors="strict")
        except UnicodeEncodeError as erreur:
            raise ValueError("Curseur de page Kerix non encodable en UTF-8") from erreur

    fiches = []
    for fiche in page["fiches"]:
        if not isinstance(fiche, dict) or not all(_texte(fiche.get(c)) for c in CHAMPS_FICHE[:-1]):
            raise ValueError("Fiche Kerix incomplète")
        if fiche.get("site") is not None and not _texte(fiche["site"]):
            raise ValueError("Site de la fiche Kerix invalide")
        champs = {champ: fiche.get(champ) for champ in CHAMPS_FICHE}
        for champ, valeur in champs.items():
            if valeur is not None:
                try:
                    valeur.encode("utf-8", errors="strict")
                except UnicodeEncodeError as erreur:
                    raise ValueError(f"Champ Kerix {champ} non encodable en UTF-8") from erreur
        fiches.append(champs)
    return fiches, json.dumps(suivante) if suivante is not None else None


def _etat(base, identifiant):
    curseur, date_gel = base.execute(
        "SELECT curseur, date_gel FROM pagination_kerix WHERE campagne=?", (identifiant,)
    ).fetchone()
    return curseur, date_gel


def _geler(base, identifiant, horloge):
    # La première fiche rencontrée pour une référence conserve ses champs source.
    base.execute("""INSERT INTO entreprises_kerix(campagne, reference, nom, ville, activite, fiche, site)
        SELECT p.campagne, f.value->>'id', f.value->>'nom', f.value->>'ville',
               f.value->>'activite', f.value->>'fiche', f.value->>'site'
        FROM pages_kerix p, json_each(p.fiches) f WHERE p.campagne=? ORDER BY p.rowid, f.key
        ON CONFLICT(campagne, reference) DO NOTHING""", (identifiant,))
    date_gel = horloge() if horloge is not None else datetime.now(timezone.utc)
    base.execute("""UPDATE pagination_kerix SET date_gel=?, effectif=(
        SELECT count(*) FROM entreprises_kerix WHERE campagne=?) WHERE campagne=?""",
        (date_gel.isoformat(), identifiant, identifiant))


def collecter(base, campagne, lire_page, *, horloge=None):
    """Appeler lire_page(rubrique, curseur) à partir de 1, puis renvoyer l'instantané figé.

    Le lecteur fournit les références canoniques et indique la dernière page
    par suivante=None. La collecte valide ses transactions sur la connexion reçue.
    """
    identifiant, rubrique = campagne.get("identifiant"), campagne.get("rubrique")
    if not _texte(identifiant) or not _texte(rubrique):
        raise ValueError("Campagne ou rubrique Kerix manquante")
    initialiser(base)
    with transaction_immediate(base):
        configuration = base.execute("SELECT rubrique FROM campagnes_kerix WHERE identifiant=?",
                                     (identifiant,)).fetchone()
        base.execute("""INSERT INTO pagination_kerix(campagne, rubrique, curseur) VALUES (?, ?, '1')
            ON CONFLICT(campagne) DO NOTHING""", (identifiant, rubrique))
        rubrique_collectee, = base.execute("SELECT rubrique FROM pagination_kerix WHERE campagne=?",
                                           (identifiant,)).fetchone()
        if rubrique_collectee != rubrique or (configuration and configuration[0] != rubrique):
            raise ValueError("La campagne Kerix est déjà associée à une autre rubrique")

    while True:
        curseur, date_gel = _etat(base, identifiant)
        if date_gel is not None:
            return lire_instantane(base, identifiant)
        page = lire_page(rubrique, json.loads(curseur)) if curseur is not None else None
        with transaction_immediate(base):
            # Une autre connexion peut avoir avancé pendant la lecture de la page.
            if _etat(base, identifiant) != (curseur, date_gel):
                continue
            if curseur is None:
                _geler(base, identifiant, horloge)
                continue

            fiches, suivante = _valider_page(page)
            if suivante == curseur or base.execute(
                "SELECT 1 FROM pages_kerix WHERE campagne=? AND curseur=?", (identifiant, suivante)
            ).fetchone():
                raise ValueError("Cycle dans la pagination Kerix")
            base.execute("INSERT INTO pages_kerix(campagne, curseur, suivante, fiches) VALUES (?, ?, ?, ?)",
                         (identifiant, curseur, suivante, json.dumps(fiches)))
            base.execute("UPDATE pagination_kerix SET curseur=? WHERE campagne=?", (suivante, identifiant))


def lire_instantane(base, identifiant):
    """Lire sur un journal initialisé la population complète, ou None pendant la collecte."""
    lignes = base.execute("""SELECT p.rubrique, p.date_gel, p.effectif,
           e.reference, e.nom, e.ville, e.activite, e.fiche, e.site
        FROM pagination_kerix p LEFT JOIN entreprises_kerix e ON e.campagne=p.campagne
        WHERE p.campagne=? AND p.date_gel IS NOT NULL ORDER BY e.reference""", (identifiant,)).fetchall()
    if not lignes:
        return None
    rubrique, date_gel, effectif = lignes[0][:3]
    fiches = [dict(zip(CHAMPS_FICHE, ligne[3:])) for ligne in lignes if ligne[3] is not None]
    return {"rubrique": rubrique, "date_gel": datetime.fromisoformat(date_gel),
            "effectif": effectif, "fiches": fiches}
