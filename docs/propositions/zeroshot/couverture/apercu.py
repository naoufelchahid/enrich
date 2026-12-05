"""Adaptateurs de démonstration hors ligne. Toutes les réponses viennent de l'exemple."""
import json
import sys

CATEGORIES = ("decideur", "repli", "generique", "sans_contact", "sans_domaine")
GENERIQUES = {"contact", "info", "accueil", "office", "hello", "support", "commercial", "sales"}


def categorie(e):
    if not e.get("domaine"):
        return "sans_domaine"
    valides = [c for c in e["candidats"] if e["verdicts"].get(c["email"]) == "valide"]
    if any(c["id"] in e["decideurs"] for c in valides):
        return "decideur"
    if valides:
        return "repli"
    return "generique" if e["generiques"] else "sans_contact"


def disponibles(e):
    index = {c["id"]: c for c in e["candidats"]}
    return [index[i] for i in e["ordre"] if i in index]


def choisir(e, passage):
    if categorie(e) in {"sans_domaine", "decideur", "repli"}:
        return None
    for statut in ([None, "indetermine"] if passage == 2 else [None]):
        for c in disponibles(e):
            if e["verdicts"].get(c["email"]) == statut:
                return c
    return None


def cible_recherche(e):
    return categorie(e) in {"generique", "sans_contact"} and not any(
        c["email"] not in e["verdicts"] for c in e["candidats"])


def confirmer(e, email, verdict):
    if verdict not in {"valide","indetermine","invalide","risque"}:
        raise ValueError("Verdict de démonstration inconnu")
    e["verdicts"][email] = verdict


def bilan(entreprises):
    parts = dict.fromkeys(CATEGORIES, 0)
    for e in entreprises:
        parts[categorie(e)] += 1
    base = len(entreprises)
    enrichies = parts["decideur"] + parts["repli"]
    return dict(base=base, enrichies=enrichies, parts=parts,
                couverture=round(100*enrichies/base, 1) if base else None)


def ajouter(e, c):
    email = c["email"].strip().casefold()
    local, sep, domaine = email.partition("@")
    if not sep or domaine != e["domaine"]:
        return
    if local in GENERIQUES or c.get("generique"):
        if email not in e["generiques"]:
            e["generiques"].append(email)
    elif c.get("id") and c.get("nom") and c.get("source") and email not in {x["email"] for x in e["candidats"]}:
        e["candidats"].append(dict(c,email=email))


def operation(nom, entree):
    campagne = json.loads(entree["etat"])
    entreprises = campagne["entreprises"]
    lot = []
    sortie = {}
    if nom == "figer_rubrique_kerix":
        uniques = {}
        for e in entreprises:
            if e["id"] not in uniques:
                uniques[e["id"]] = e
                for champ in ("candidats","generiques","ordre","decideurs"):
                    e.setdefault(champ, [])
                e.setdefault("verdicts", {})
        campagne["entreprises"] = list(uniques.values())
        campagne.setdefault("journal", [])
    elif nom == "serp_domaines_manquants":
        for e in entreprises:
            if not e.get("domaine"):
                lot.append(e["id"])
                e["dernier"] = nom
    elif nom == "rattacher_domaines_serp":
        for e in entreprises:
            if e.get("dernier") == "serp_domaines_manquants":
                e["domaine"] = e["exemple"].get("serp_domaine_confirme")
    elif nom.startswith("recherche_"):
        for e in entreprises:
            if cible_recherche(e) and (nom != "recherche_2_harvestapi" or e.get("profils_linkedin")):
                lot.append(e["id"])
                for c in e["exemple"].get(nom, []):
                    ajouter(e, c)
                e["dernier"] = nom
    elif nom.startswith("preparer_classement"):
        dossiers = [dict(id=e["id"], candidats=e["candidats"]) for e in entreprises
                    if categorie(e) in {"sans_contact","generique"} and e["candidats"]]
        sortie["dossiers"] = json.dumps(dict(brief=campagne["brief"], entreprises=dossiers), ensure_ascii=False)
    elif nom.startswith("verification_"):
        passage = int(nom.split("_")[1])
        rangs = entree["classement"]
        for e in entreprises:
            if categorie(e) not in {"sans_contact","generique"} or not e["candidats"]:
                continue
            personnes = [r for r in rangs if r["entreprise"] == e["id"]]
            ids = [r["candidat"] for r in personnes]
            if len(set(ids)) != len(ids) or set(ids) != {c["id"] for c in e["candidats"]}:
                raise ValueError("Classement incomplet ou non rattaché aux candidats")
            e["ordre"] = ids
            e["decideurs"] = [r["candidat"] for r in personnes if r["role"] == "decideur"]
            c = choisir(e, passage)
            if c:
                email = c["email"]
                lot.append(dict(entreprise=e["id"], email=email))
                confirmer(e,email,e["exemple"].get(nom,{}).get(email,"indetermine"))
                e["dernier"] = nom
    elif nom == "bilan_et_vues_twenty":
        campagne["tableau"] = bilan(entreprises)
        for e in entreprises:
            e["categorie"] = categorie(e)
            if e["categorie"] in {"decideur","repli"}:
                e["contact_retenu"] = next(c["id"] for c in disponibles(e) if e["verdicts"].get(c["email"])=="valide")
    elif nom not in {"reste_a_traiter","aucun_repli_necessaire"}:
        raise ValueError(nom)
    if lot:
        campagne["journal"].append(dict(passage=nom,lot=lot))
    sortie["etat"] = json.dumps(campagne,ensure_ascii=False)
    if nom == "reste_a_traiter":
        reste = any(categorie(e) in {"sans_contact","generique"} for e in entreprises)
        return dict(output=sortie,signals={"suite":"repli" if reste else "termine"},diagnostic=None)
    return sortie


if __name__ == "__main__":
    json.dump(operation(sys.argv[1],json.load(sys.stdin)),sys.stdout,ensure_ascii=False)
