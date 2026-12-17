"""Connecteurs synthétiques réservés au montage Bubblewrap de recette."""

import json
import os
import re
import time
from pathlib import Path

from enrich.prospection.consolidation import Attestation
from enrich.prospection.journal import Journal, encoder
from enrich.prospection.preuves import conserver
from enrich.prospection.tinyfish import Regulateur
from enrich.prospection.verification import Controle
from enrich.storage import Store

OUT = Path("/out")
SPEC = Path("/ressources")


def exemple(role):
    texte = (SPEC / "prompts" / (role + ".md")).read_text()
    return json.loads(re.findall(r"```json\s*(.*?)```", texte, re.DOTALL)[-1])


LINKEDIN = (OUT / "source-linkedin").is_file() or os.getenv(
    "RECETTE_SOURCE"
) == "linkedin"
SITE = {
    "ville": "Rabat",
    "site_web": "https://atlas.example/",
    "activite_principale": "Distribution de fournitures de bureau",
    "telephone": "0537000000",
    "email_standard": "contact@atlas.example",
}
PERSO = {
    "fonction_actuelle": "Directrice commerciale",
    "profil_linkedin": "https://linkedin.example/in/nadia",
    "email_nominatif": "n.exemple@atlas.example",
}
AVANT = {
    "email_nominatif": "nadia@atlas.example",
    "fonction_actuelle": "Commerciale",
    "site_web": "https://ancien.example/",
    "activite_principale": "Distribution",
}


def propositions(champs, id):
    return [
        {
            "fiche": "personne" if k in PERSO else "entreprise",
            "champ": k,
            "avant": AVANT.get(k),
            "apres": v,
            "preuve": id,
            "motif": "Valeur publiée",
        }
        for k, v in champs.items()
    ]


def initialiser():
    if LINKEDIN:
        (OUT / "source-linkedin").touch()
    j = Journal(Store(OUT / "simulation.sqlite"))
    from enrich.prospection.ressources import activer

    activer(j, {"version": "v1"})
    from types import SimpleNamespace

    from enrich.prospection.plan import Plan, enregistrer
    from enrich.prospection.selection import modifier

    with j.store.transaction() as db:
        enregistrer(
            db,
            "w",
            Plan(
                operation="plan",
                version=0,
                expediteur="e1",
                jours=[3],
                fuseau="UTC",
                plages=[{"debut": "10:00", "fin": "11:00"}],
                plafond=5,
            ),
        )
        modifier(
            db,
            "w",
            "u",
            SimpleNamespace(
                operation="s",
                action="selectionner",
                personnes=[SimpleNamespace(id="a", version=0)],
            ),
        )
    ref = SimpleNamespace(id="p", revision=1)
    for role in ("persona", "recherche", "angle"):
        r = exemple(role)
        if role == "recherche":
            r["sources"][0]["extrait"] += " Extension du réseau annoncée. " + " ".join(
                SITE.values()
            )
            if not LINKEDIN:
                r["sources"].append(
                    dict(
                        r["sources"][0],
                        portee="personne",
                        id="perso",
                        extrait="Nadia Exemple chez Atlas Exemple "
                        + " ".join(PERSO.values()),
                        fait="Coordonnées professionnelles publiées",
                    )
                )
                r["corrections_crm"] = propositions(SITE, "s1") + propositions(
                    PERSO, "perso"
                )
        if role == "persona":
            r.update(
                acces="disponible",
                profil_linkedin=PERSO["profil_linkedin"],
                concordance_employeur="concordant",
                entreprise_actuelle="Atlas Exemple",
                limites_analyse=["Aucune publication fournie"],
            )
            r["sources"] = [
                {
                    "id": "e1",
                    "origine": "linkedin",
                    "reference": PERSO["profil_linkedin"],
                    "date": "2026-12-16",
                }
            ]
            for f in r["faits_confirmes"]:
                f.update(sources=["e1"], observation=r[f["champ"]])
            r["hypotheses"][0]["sources"] = ["e1"]
            if LINKEDIN:
                r["corrections_crm"] = propositions(PERSO, "e1")
        (OUT / (role + ".json")).write_text(
            encoder(
                {
                    "parcours_id": ref.id,
                    "revision": 2 if role == "angle" else ref.revision,
                    "role": role,
                    "etat": "ok",
                    "motif": None,
                    "resultat": r,
                }
            )
        )
    (OUT / "identification.json").write_text(encoder({"preuve_id": "lecture"}))


class Banc:
    def simulation_message(self, role, ctx):
        r = exemple(role)
        if role == "writer":
            r["email"]["destinataire_id"] = ctx["destinataire_id"]
            if ctx["version"] > 1:
                r["corrections"] = {
                    "version": ctx["version"],
                    "version_precedente": ctx["version"] - 1,
                    "corrections_appliquees": [1],
                    "modifications_effectuees": [
                        {"rang": 1, "changement": "Préciser le périmètre régional"}
                    ],
                }
                r["email"]["objet"] = "Rentabilité des implantations régionales"
        else:
            r.update(
                version=ctx["version"],
                destinataire_id=ctx["destinataire_id"],
                empreinte=ctx["empreinte"],
                angle_controle="charges",
                niveau_personnalisation="A",
                motif="Le processus et le bénéfice sont explicites.",
                points_forts=[],
                corrections=[],
                verdict="accepted",
            )
            for bloc in (
                "lecture_destinataire",
                "lecture_commerciale",
                "controle_redactionnel",
            ):
                for c in r[bloc].values():
                    c.update(evaluation="conforme", observation="Contrôle simulé")
            if LINKEDIN and ctx["version"] == 1:
                r["lecture_commerciale"]["coherence_angle"].update(
                    evaluation="non_conforme", observation="Objet imprécis"
                )
                r.update(
                    verdict="rejected",
                    motif="Objet imprécis",
                    corrections=[
                        {
                            "passage": "Objet",
                            "faiblesse": "Périmètre absent",
                            "consequence": "Ambiguïté",
                            "action": "Préciser le périmètre régional",
                        }
                    ],
                )
        (OUT / (role + ".json")).write_text(
            encoder(
                {
                    "parcours_id": self.ref.id,
                    "revision": self.ref.revision,
                    "role": role,
                    "etat": "ok",
                    "motif": None,
                    "resultat": r,
                }
            )
        )

    jour = "2026-12-16"
    instant = 100
    adresse = "nadia@atlas.example"

    def __init__(self, task):
        if (
            task != "sonde"
            or not (OUT / "isolation.json").is_file()
            or Path("/home").exists()
        ):
            raise PermissionError("Banc isolé requis")
        self.journal = Journal(Store(OUT / "simulation.sqlite"))
        self.ref = self.journal.active()
        self.crm = self

    def tracer(self, n):
        with (OUT / "ordre.txt").open("a") as f:
            f.write(n + "\n")

    def conserver(self, role, resultat):
        conserver(self.journal, self.ref, role, resultat)
        (OUT / ("sortie-" + role + ".json")).write_text(encoder(resultat))

    def ressources(self, role):
        if role == "identification":
            return "Identifier le profil individuel et rendre preuve_id uniquement."
        return [
            (SPEC / p).read_text()
            for p in (
                "prompts/commun.md",
                f"prompts/{role}.md",
                f"skills/enrich-{role}/SKILL.md",
            )
        ]

    def entree(self, role, data):
        if role == "angle":
            return data["dossier"]
        d = {
            "date_reference": self.jour,
            "entreprise": {
                "id": "e",
                "raison_sociale": "Atlas Exemple",
                "ville": None,
                "site_web": AVANT["site_web"],
                "activite_principale": "Distribution",
            },
            "contact": {
                "id": "a",
                "nom": "Nadia Exemple",
                "email_nominatif": self.adresse,
                "fonction_actuelle": AVANT["fonction_actuelle"],
                "profil_linkedin": None,
            },
            "observations": "Exemple fictif de recette",
        }
        if role in ("persona", "recherche"):
            # Suspendre les deux branches pour démontrer la précocité de l'invitation.
            limite = time.monotonic() + 40
            while not (OUT / "invitation").exists():
                if time.monotonic() > limite:
                    raise TimeoutError("Signal précoce absent")
                time.sleep(0.1)
            self.tracer("reprise_" + role)
        if role == "recherche":
            reg = Regulateur(self.journal.store, "simulation")

            def reserver(t):
                return reg.reserver(
                    "p",
                    "contact",
                    "fetch_content",
                    {"url": "https://atlas.example/"},
                    t,
                )

            assert reserver(0)["etat"] == "attente"
            reg.quota("fetch_content", 1, 50)
            reg.terminer(reserver(0), 1, "limite", retry=8)
            assert reserver(8)["prochain"] == 9
            reg.terminer(reserver(9), 10, "limite")
            assert reserver(25)["prochain"] == 26
            reg.terminer(reserver(26), 27, "ok", resultat="Atlas Exemple à Rabat")
            assert (
                reg.reserver(
                    "q", "site", "fetch_content", {"url": "https://atlas.example/"}, 35
                )["etat"]
                == "attente"
            )
            reg.quota("fetch_content", 1, 100)
            assert (
                reg.reserver(
                    "q", "site", "fetch_content", {"url": "https://atlas.example/"}, 51
                )["etat"]
                == "reserve"
            )
            self.tracer("quota_repris")
            d.update(
                budget_restant=19,
                quota="disponible",
                curseur_reprise=None,
                preuves_reutilisables=[],
            )
        return d

    def lecture(self, out):
        if out != {"preuve_id": "lecture"}:
            raise ValueError("Lecture absente")
        return {
            "personne_id": "a",
            "profil_id": "li",
            "preuve_id": "lecture",
            "individuel": True,
            "identite": True,
            "date": self.jour,
        }

    def invitation(self, profil):
        self.tracer("invitation_simulee")
        (OUT / "invitation").touch(exist_ok=False)
        return {"etat": "envoyee", "reference": "mock"}

    def attester(self, s, c):
        if (SITE | PERSO).get(c.champ) != c.apres:
            return None
        if LINKEDIN:
            if s.id != "e1" or s.reference != PERSO["profil_linkedin"]:
                return None
        elif c.apres not in s.extrait:
            return None
        return Attestation(
            "linkedin" if LINKEDIN else "officiel",
            s.reference if LINKEDIN else s.url,
            self.jour,
            "e",
            "a" if c.champ in PERSO else None,
            c.champ,
            c.apres,
            True,
            True,
        )

    def lire(self, id, champ):
        if (OUT / ("crm-" + champ)).exists():
            return id, (SITE | PERSO)[champ], 2
        return id, AVANT.get(champ), 1

    def modifier(self, id, champ, avant, apres, version):
        assert (id, avant, apres, version) == (
            "a" if champ in PERSO else "e",
            AVANT.get(champ),
            (SITE | PERSO)[champ],
            1,
        )
        (OUT / ("crm-" + champ)).touch(exist_ok=False)
        return id

    def verifier(self, cle, revision):
        assert revision == 2 and cle == PERSO["email_nominatif"]
        return Controle(cle, revision, 100, ["ok"])

    def eligible(self, cle):
        return cle == PERSO["email_nominatif"]

    def depart(self):
        return None

    def standards(self):
        return []

    def decision(self):
        r = json.loads((OUT / "sortie-recherche.json").read_text())["resultat"]
        p = json.loads((OUT / "sortie-persona.json").read_text())["resultat"]
        sources = [
            {k: s[k] for k in ("id", "url", "consultation", "type", "extrait")}
            for s in r["sources"]
            if s["portee"] == "entreprise"
        ]
        sources.append(
            {
                "id": "e1",
                "url": p["profil_linkedin"],
                "consultation": self.jour,
                "type": "linkedin",
                "extrait": p["fonction_actuelle"],
            }
        )
        return {
            "mode": "commercial",
            "date_reference": self.jour,
            "version_profil_commercial": "v1",
            "activite": r["activite_principale"]["valeur"],
            "fonction": p["fonction_actuelle"],
            "observations": r["sources"][0]["extrait"],
            "sources": sources,
        }


if __name__ == "__main__":
    initialiser()


def references(ref, token):
    return {
        "operation": "soumettre",
        "parcours_id": ref.id,
        "revision": ref.revision,
        "validation_id": token,
        "tentative_id": "t1",
    }


def demander(banc, token):
    from enrich.prospection.sender import SenderInput
    from enrich.prospection.validation import verifier

    ref = banc.ref
    m = verifier(banc.journal, ref, token)
    ctx = SenderInput(
        date_reference="2026-12-16",
        mode=m["mode"],
        validation_id=token,
        empreinte=m["empreinte"],
        tentative_id="t1",
        etat_durable={"engagement": False, "verification": "ok"},
    )
    (OUT / "operation_sender.json").write_text(encoder(references(ref, token)))
    return {
        "instructions": [
            *banc.ressources("sender"),
            "Rends uniquement les cinq arguments de l'opération autorisée dans le banc.",
        ],
        "entree": {
            "parcours_id": ref.id,
            "revision": ref.revision,
            "role": "sender",
            "donnees": ctx.model_dump(),
        },
    }


def sender(banc, token, operation):
    from datetime import UTC, datetime, timedelta

    from enrich.prospection.capacites import Session
    from enrich.prospection.depart import Conditions, Depart
    from enrich.prospection.fournisseur import Confirmation, Fournisseur
    from enrich.prospection.sender import SenderInput
    from enrich.prospection.validation import verifier

    j, ref = banc.journal, banc.ref
    m = verifier(j, ref, token)
    banc.tracer("validation_resolue")
    now = datetime(2026, 12, 16, 10, tzinfo=UTC)
    plan = Conditions(
        now,
        now + timedelta(hours=1),
        5,
        "e1",
        "Samir Idrissi\nConsultant",
        True,
        True,
        (),
    )

    def appeler(cle, msg):
        with (OUT / "appels.jsonl").open("a") as f:
            f.write(encoder({"correlation": cle, "empreinte": msg["empreinte"]}) + "\n")
        return Confirmation(cle, "accepte", "simulation-1", "Acceptation simulée")

    transport = Fournisseur(
        appeler,
        lambda k: None,
        {"direct", "sans_signature", "sans_retry", "correlation", "arbitrage"},
    )
    service = Depart(
        Session(j, ref, "sender", {"depart_controle"}),
        lambda m: plan,
        lambda a: True,
        transport,
        lambda: now,
    )
    if encoder(operation) != encoder(references(ref, token)):
        raise PermissionError("Demande Sender hors portée")
    r = service.depart_controle(**operation)
    ident = {"parcours_id": ref.id, "revision": ref.revision, "role": "sender"}
    (OUT / "sender.json").write_text(
        encoder(dict(ident, etat="ok", motif=None, resultat=r.model_dump()))
    )
    ctx = SenderInput(
        date_reference="2026-12-16",
        mode=m["mode"],
        validation_id=token,
        empreinte=m["empreinte"],
        tentative_id="t1",
        etat_durable=r.model_dump(),
    )
    return {
        "instructions": banc.ressources("sender"),
        "entree": dict(ident, donnees=ctx.model_dump()),
    }
