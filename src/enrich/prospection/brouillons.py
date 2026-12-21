"""Essai local isolé du Sender, de ses sélections et de son plafond."""

import fcntl
import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from subprocess import CalledProcessError
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, model_validator

from enrich.crm import Twenty, email_key

from .catalogue_fixe import ACTIF, catalogue_fixe, valider_selection
from .enveloppes import Ferme
from .journal import Conflit, opposition
from .plan import Plage, Plan, creneau
from .ressources_brouillons import AXES, PREFIXES

BOITE = "n.chahid@contextelab.ma"
ZONE = ZoneInfo("Africa/Casablanca")


Approche = Literal["transformation", "operationnelle", "segmentation"]
Segment = Literal["petite", "moyenne", "grande"]
TAILLE_INCONNUE = "Examen humain · Effectif non vérifié. Choisissez un segment et enregistrez le plan."


def effectif(valeur):
    texte = str(valeur or "").strip()
    if texte.isdecimal() and len(texte) <= 9 and int(texte) > 0:
        return int(texte)
    return None


def segmenter(nombre: int | None) -> Segment | None:
    if not nombre or nombre < 1:
        return None
    if nombre < 50:
        return "petite"
    return "moyenne" if nombre < 250 else "grande"


class Options(Ferme):
    # Une ancienne opération active peut encore se terminer en mode automatique.
    approche: Approche | None = None
    segments: dict[str, Segment] = Field(default_factory=dict)
    campagnes: list[str] = Field(default_factory=list)
    choix: list[str] = Field(default_factory=list)
    debut: str = "09:00"
    fin: str = "18:00"
    jours: list[int] = Field(default_factory=lambda: [1, 2, 3, 4, 5], min_length=1)
    plafond: int = Field(default=28, ge=1, le=1000)
    minutes: int = Field(default=10, ge=1, le=1440)

    def plan(self):
        return Plan(
            operation="brouillons",
            version=1,
            expediteur=BOITE,
            fuseau=ZONE.key,
            jours=self.jours,
            plages=[Plage(debut=self.debut, fin=self.fin)],
            plafond=self.plafond,
        )

    @model_validator(mode="after")
    def verifier(self):
        self.plan()
        if len(set(self.choix)) != len(self.choix):
            raise ValueError("Doublon")
        return self


class Commande(Ferme):
    mode: Literal["lire", "sauver", "demarrer", "pause", "valider", "reprogrammer"]
    cible: str | None = None
    numero: int | None = Field(default=None, ge=1, le=3, strict=True)
    version: int | None = None
    options: Options | None = None

    @model_validator(mode="after")
    def verifier_approche(self):
        if self.mode in ("valider", "reprogrammer"):
            if (
                not self.cible
                or self.options
                or (self.mode == "valider") != (self.numero is not None)
            ):
                raise ValueError("Décision incomplète")
        elif self.cible is not None or self.numero is not None:
            raise ValueError("Décision inattendue")
        if self.mode == "demarrer" and (
            not self.options or self.options.approche != "segmentation"
        ):
            raise ValueError(
                "Actualisez le plan pour utiliser la nouvelle approche par segment."
            )
        return self


class VersionRefusee(Ferme):
    objet: str
    corps: str
    decision: dict[str, str]
    erreurs: list[str]


class Examen(Ferme):
    versions: list[VersionRefusee] = Field(default_factory=list)
    empreinte: str
    objet: str
    corps: str
    motifs: list[list[str]]


class Etat(Ferme):
    version: int = 0
    actif: bool = False
    options: Options = Field(default_factory=Options)
    dates: dict[str, float] = Field(default_factory=dict)
    refus: dict[str, str] = Field(default_factory=dict)
    approbations: dict[str, int] = Field(default_factory=dict)
    examens: dict[str, Examen] = Field(default_factory=dict)
    incident: str = ""
    en_cours: str = ""
    empreintes: dict[str, str] = Field(default_factory=dict)
    dernier: float | None = None
    traces: dict[str, list[str]] = Field(default_factory=dict)
    decisions: dict[str, dict[str, str]] = Field(default_factory=dict)
    angles: dict[str, str] = Field(default_factory=dict)


def lire(db, espace):
    db.execute(
        "CREATE TABLE IF NOT EXISTS campagnes_brouillons(espace TEXT PRIMARY KEY, etat TEXT NOT NULL)"
    )
    row = db.execute(
        "SELECT etat FROM campagnes_brouillons WHERE espace=?", (espace,)
    ).fetchone()
    return Etat.model_validate_json(row[0]) if row else Etat()


def ecrire(db, espace, e):
    e.version += 1
    db.execute(
        "INSERT OR REPLACE INTO campagnes_brouillons VALUES(?,?)",
        (espace, e.model_dump_json()),
    )


def prochaine(e, maintenant):
    plan = e.options.plan()
    dates = [datetime.fromtimestamp(x, UTC) for x in e.dates.values()]
    derniere = max([d.timestamp() for d in dates] + [e.dernier or 0])
    t = (
        max(
            maintenant,
            datetime.fromtimestamp(derniere, UTC)
            + timedelta(minutes=e.options.minutes),
        )
        if derniere
        else maintenant
    )
    for i in range(9):
        jour = t.astimezone(ZONE).date() + timedelta(days=i)
        if sum(d.astimezone(ZONE).date() == jour for d in dates) >= plan.plafond:
            continue
        debut = datetime.fromisoformat(f"{jour}T{e.options.debut}").replace(tzinfo=ZONE)
        candidat = max(t, debut.astimezone(UTC))
        if creneau(plan, candidat):
            return candidat
    raise Conflit("Plage indisponible")


def pages(client, collection, profondeur):
    params = {"depth": profondeur, "limit": 60}
    while True:
        r = client.get(collection, params=params).raise_for_status().json()
        yield from r["data"][collection]
        info = r["pageInfo"]
        if not info["hasNextPage"]:
            return
        if not info["endCursor"] or info["endCursor"] == params.get("starting_after"):
            raise Conflit("Pagination invalide")
        params["starting_after"] = info["endCursor"]


def catalogue(settings):
    with Twenty(settings).client as client:
        campagnes = {
            p: c
            for c in pages(client, "sectorCampaigns", 0)
            if c["authorizedAccount"] == settings.account_id
            and c["campaignState"] == "succeeded"
            for p in c.get("createdPeople") or []
        }
        lignes = []
        for p in pages(client, "people", 1):
            c = campagnes.get(p["id"])
            if not c:
                continue
            co = p.get("company") or {}
            a = email_key(p)
            motif = ""
            if not co.get("name"):
                motif = "Entreprise non renseignée"
            elif (
                not a
                or p["prospectingUnsubscribed"] not in (False, None)
                or p.get("sectorSendStatus") != "PENDING"
                or p.get("campaignStatus")
                or p.get("prospectionStatus") not in (None, "NONE")
                or a.endswith("@contextelab.ma")
            ):
                motif = "Adresse absente, fiche déjà traitée ou exclue"
            lignes.append(
                {
                    "id": p["id"],
                    "nom": " ".join(
                        filter(
                            None,
                            [p["name"].get("firstName"), p["name"].get("lastName")],
                        )
                    ),
                    "identite": p["name"],
                    "adresse": a,
                    "origine": c["id"],
                    "campagne": c["name"],
                    "poste": p["jobTitle"],
                    "entreprise": p["companyId"],
                    "societe": co.get("name") or "",
                    "linkedin": (p.get("linkedinLink") or {}).get("primaryLinkUrl"),
                    "site": (co.get("domainName") or {}).get("primaryLinkUrl"),
                    "description": (co.get("apifyCompanyDescription") or "")[:3500],
                    "effectif": effectif(co.get("sectorCompanySize"))
                    or effectif(co.get("apifyCompanySize")),
                    "secteur_entreprise": co.get("activitySector"),
                    "secteur": (p.get("sectorPersonSource") or {}).get("industry"),
                    "statut": p.get("campaignStatus"),
                    "motif": motif,
                }
            )
        return lignes


def empreinte(ligne, approche="segmentation"):
    if approche != "segmentation":
        ligne = {
            k: v
            for k, v in ligne.items()
            if k not in ("effectif", "secteur_entreprise")
        }
    return sha256(json.dumps(ligne, sort_keys=True).encode()).hexdigest()


def motif(db, e, l, *, ignorer_refus=False):
    p = l["id"]
    if p in e.dates:
        return "Déposé"
    if p == e.en_cours:
        return "Dépôt à vérifier"
    if not ignorer_refus and p in e.refus:
        return e.refus[p]
    if l["motif"]:
        return l["motif"]
    adresse = l["adresse"]
    if (
        opposition(db, p, adresse)
        or db.execute("SELECT 1 FROM pr_cibles WHERE cle=?", (adresse,)).fetchone()
    ):
        return "Adresse opposée ou réservée"
    if not db.execute(
        """SELECT 1 FROM writes w JOIN campaigns c ON w.rank=c.rank
        WHERE w.crm_id=? AND c.campaign_id=? AND w.operation=? AND w.outcome='created' AND w.resolved=1""",
        (p, l["origine"], "email:" + adresse),
    ).fetchone():
        return "Import qualifié à vérifier"
    return ""


def afficher(t):
    return t.astimezone(ZONE).strftime("%d/%m/%Y à %H:%M:%S")


def variantes_actives(dossier):
    try:
        selection = json.loads((dossier / ACTIF).read_text())
    except FileNotFoundError:
        return {"etat": "absente"}
    except (OSError, ValueError):
        return {"etat": "illisible"}
    try:
        ids = valider_selection(
            catalogue_fixe(Path(__file__).resolve().parents[3], "HEAD"), selection
        )
    except (OSError, CalledProcessError):
        return {"etat": "illisible"}
    except (ValueError, KeyError, TypeError):
        return {"etat": "perimee"}
    return {
        "etat": "active",
        "total": len(ids),
        **{
            taille: sum(cle.startswith(prefixe) for cle in ids)
            for taille, prefixe in (("petite", "P"), ("moyenne", "M"), ("grande", "G"))
        },
    }


def etape_observee(dossier, e, maintenant):
    """Dernier jalon du dossier courant, sans exposer ses données de travail."""
    seuil = max(
        e.dernier or 0, max(e.dates.values(), default=0), maintenant.timestamp() - 3600
    )
    jalons = {
        "prise.json": "Recherche et identification",
        "options.json": "Choix de la variante",
        "decision.json": "Assemblage",
        "writer.json": "Relecture",
        "validation.json": "Contrôle final",
    }
    for chemin in dossier.glob("tmp*/plan.json"):
        try:
            if chemin.stat().st_mtime <= seuil:
                continue
            plan = json.loads(chemin.read_text())
            if (
                plan["options"] != e.options.model_dump(mode="json")
                or plan["fiche"]["id"] != e.options.choix[0]
                or datetime.fromisoformat(plan["instant"]).timestamp() <= seuil
            ):
                continue
            fichiers = [
                (f.stat().st_mtime_ns, jalons[f.name])
                for f in chemin.parent.iterdir()
                if f.name in jalons
            ]
            return max(fichiers, default=(0, "Pilotage"))[1]
        except (OSError, KeyError, TypeError, ValueError):
            continue
    return None


def version_autorisee(dossier, e, fiche, numero):
    """Seul le jugement éditorial peut être remplacé par une décision humaine."""
    examen = e.examens.get(fiche["id"])
    if (
        not examen
        or examen.empreinte != empreinte(fiche)
        or not 1 <= numero <= len(examen.versions)
    ):
        raise Conflit()
    v = examen.versions[numero - 1]
    try:
        cat = catalogue_fixe(Path(__file__).resolve().parents[3], "HEAD")
        ids = valider_selection(cat, json.loads((dossier / ACTIF).read_text()))
        cle = v.decision["combinaison"]
        axe = AXES[v.decision["angle"]]
        impose = e.options.segments.get(fiche.get("entreprise"))
        if (
            v.erreurs
            or cle not in ids
            or not cle.startswith(PREFIXES[axe])
            or (impose and AXES[impose] != axe)
            or v.objet != cat["modeles"][cle.split("-")[0]]["objet"]
            or v.corps.split("\n\n")[1:] != cat["mails"][cle]
        ):
            raise Conflit()
    except (OSError, CalledProcessError, KeyError, TypeError, ValueError) as exc:
        raise Conflit() from exc
    return v


def remettre_en_file(db, settings, cmd, droits, lot, e):
    p = cmd.cible
    fiches = {l["id"]: l for l in lot if l["id"] in droits}
    fiche = fiches.get(p)
    if (
        not fiche
        or e.en_cours
        or e.options.approche != "segmentation"
        or not e.refus.get(p, "").startswith("Examen humain")
        or fiche["origine"] not in e.options.campagnes
        or p in e.options.choix
        or any(
            i not in fiches or fiches[i]["adresse"] == fiche["adresse"]
            for i in e.options.choix
        )
        or motif(db, e, fiche, ignorer_refus=True)
        or variantes_actives(settings.data_dir)["etat"] != "active"
    ):
        raise Conflit()
    if cmd.mode == "valider":
        version = version_autorisee(settings.data_dir, e, fiche, cmd.numero)
        e.approbations[p] = cmd.numero
    else:
        e.examens.pop(p, None)
        e.approbations.pop(p, None)
        e.decisions.pop(p, None)
        e.angles.pop(p, None)
    db.execute("""CREATE TABLE IF NOT EXISTS decisions_brouillons(
        espace TEXT NOT NULL, horodatage TEXT NOT NULL, compte TEXT NOT NULL,
        contact TEXT NOT NULL, action TEXT NOT NULL, version_plan INTEGER NOT NULL,
        motif TEXT NOT NULL, numero INTEGER, combinaison TEXT, empreinte_texte TEXT)""")
    db.execute(
        """INSERT INTO decisions_brouillons
        (espace,horodatage,compte,contact,action,version_plan,motif,numero,combinaison,empreinte_texte)
        VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (
            settings.workspace_id,
            datetime.now(UTC).isoformat(),
            settings.account_id,
            p,
            cmd.mode,
            e.version,
            e.refus[p],
            cmd.numero,
            version.decision["combinaison"] if cmd.numero else None,
            sha256((version.objet + "\n" + version.corps).encode()).hexdigest()
            if cmd.numero
            else None,
        ),
    )
    del e.refus[p]
    e.options.choix.append(p)
    e.empreintes[p] = empreinte(fiche)
    ecrire(db, settings.workspace_id, e)


def piloter(db, settings, cmd, droits, lot):
    espace = settings.workspace_id
    e = lire(db, espace)
    if cmd.mode in ("valider", "reprogrammer"):
        if cmd.version != e.version:
            raise Conflit()
        with (settings.data_dir / "brouillons.lock").open("a") as verrou:
            try:
                fcntl.flock(verrou, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise Conflit() from exc
            remettre_en_file(db, settings, cmd, droits, lot, e)
        cmd = Commande(mode="lire")
    lignes = []
    dernier = None
    ecarts = {}
    for id, t in sorted(e.dates.items(), key=lambda r: r[1]):
        if dernier is not None:
            ecarts[id] = int(t - dernier)
        dernier = t
    for l in lot:
        id = l["id"]
        if id not in droits:
            continue
        ligne = {
            k: l[k] for k in ("id", "nom", "campagne", "origine", "societe", "poste")
        }
        ligne.update(
            entreprise=l.get("entreprise"),
            effectif=l.get("effectif"),
            segment=segmenter(l.get("effectif")),
            segmentTraite=e.angles.get(id)
            if e.angles.get(id) in ("petite", "moyenne", "grande")
            else None,
            decision=e.decisions.get(id),
            tailleAVerifier=e.refus.get(id) == TAILLE_INCONNUE,
        )
        ligne["motif"] = motif(db, e, l)
        if e.refus.get(id, "").startswith("Examen humain") and not motif(
            db, e, l, ignorer_refus=True
        ):
            ligne["reprogrammable"] = (
                l["origine"] in e.options.campagnes
                and e.options.approche == "segmentation"
            )
        if id in e.approbations:
            ligne["approuvee"] = e.approbations[id]
        if (
            e.refus.get(id, "").startswith("Examen humain")
            and id in e.examens
            and e.examens[id].empreinte
            in (
                empreinte(l),
                empreinte(l, None),
            )
        ):
            ligne["examen"] = e.examens[id].model_dump(
                exclude={"empreinte"}, exclude_defaults=True
            )
        if id in e.dates:
            ligne.update(
                date=afficher(datetime.fromtimestamp(e.dates[id], UTC)),
                ecart=ecarts.get(id),
            )
        lignes.append(ligne)
    eligibles = {l["id"] for l in lignes if not l["motif"]}
    if cmd.mode != "lire":
        if cmd.version != e.version:
            raise Conflit()
        if cmd.mode == "pause":
            e.actif = False
        else:
            o = cmd.options
            if e.actif or e.en_cours or not o or not set(o.choix) <= eligibles:
                raise Conflit()
            groupes = {l["origine"] for l in lignes}
            autorisees = {
                l["entreprise"]
                for l in lignes
                if l["origine"] in o.campagnes and l.get("entreprise")
            }
            if not set(o.segments) <= autorisees:
                raise Conflit("Segment hors campagne")
            for ligne in lignes:
                if (
                    ligne["origine"] in o.campagnes
                    and ligne["tailleAVerifier"]
                    and (ligne["entreprise"] in o.segments or ligne["segment"])
                ):
                    del e.refus[ligne["id"]]
                    ligne["tailleAVerifier"] = False
                    ligne["motif"] = motif(
                        db, e, next(l for l in lot if l["id"] == ligne["id"])
                    )
            fiches = {
                l["id"]: l
                for l in lot
                if l["id"] in o.choix and l["origine"] in o.campagnes
            }
            if (
                not set(o.campagnes) <= groupes
                or set(fiches) != set(o.choix)
                or len({l["adresse"] for l in fiches.values()}) != len(fiches)
            ):
                raise Conflit("Campagne invalide ou doublon")
            for p in list(e.approbations):
                if p not in fiches:
                    if p not in e.dates:
                        e.refus[p] = "Examen humain · Version retirée du plan"
                        del e.approbations[p]
                elif e.empreintes[p] != empreinte(fiches[p], o.approche):
                    raise Conflit()
            e.empreintes = {p: empreinte(l, o.approche) for p, l in fiches.items()}
            e.options = o
            e.actif = cmd.mode == "demarrer"
            if e.actif and not o.choix:
                raise Conflit()
            e.incident = ""
        ecrire(db, espace, e)
        return piloter(db, settings, Commande(mode="lire"), droits, lot)
    opts = e.options.model_dump()
    opts["segments"] = {
        k: v
        for k, v in opts["segments"].items()
        if any(l["entreprise"] == k for l in lignes)
    }
    if not e.actif and not e.en_cours:
        opts["approche"] = "segmentation"
    opts["choix"] = [p for p in e.options.choix if p in eligibles]
    maintenant = datetime.now(UTC)
    jour = maintenant.astimezone(ZONE).date()
    etape = None
    if (
        e.actif
        and not e.en_cours
        and e.options.choix
        and e.options.choix[0] in eligibles
    ):
        etape = etape_observee(settings.data_dir, e, maintenant)
    return {
        "variantes": variantes_actives(settings.data_dir),
        "depotsJour": sum(
            datetime.fromtimestamp(t, ZONE).date() == jour for t in e.dates.values()
        ),
        "etape": etape,
        "version": e.version,
        "actif": e.actif,
        "verrou": bool(e.en_cours),
        "options": opts,
        "lignes": lignes,
        "incident": e.incident,
        "prochain": afficher(prochaine(e, maintenant))
        if e.actif and not e.en_cours and not etape
        else "",
    }
