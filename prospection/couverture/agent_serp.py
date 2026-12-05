"""Appel du rôle de rattachement au moyen de Codex Server App."""

import json
import os
import selectors
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic


_ROLE = Path(__file__).resolve().parents[1] / "zeroshot"
INSTRUCTIONS = (_ROLE / "rattachement-serp.md").read_text(encoding="utf-8")
SCHEMA = json.loads((_ROLE / "rattachement-serp.schema.json").read_text(encoding="utf-8"))
VERSION_INSTRUCTIONS = sha256(INSTRUCTIONS.encode()).hexdigest()
# Une révision des contrôles du service invalide aussi les jugements conservés.
VERSION_CONTRAT = sha256(json.dumps({"schema": SCHEMA, "validation_service": 2},
                                    sort_keys=True).encode()).hexdigest()


class AgentSerp:
    def __init__(self, modele=None, *, delai=90):
        self.modele = modele or os.environ.get("ENRICH_MODELE_SERP", "gpt-6.1-sol")
        self.delai = delai

    def decider(self, entree):
        commande = [
            "codex", "app-server", "--stdio", "--disable", "shell_tool", "--disable", "apps",
            "-c", "mcp_servers={}", "-c", 'web_search="disabled"',
        ]
        with TemporaryDirectory(prefix="enrich-serp-") as dossier, subprocess.Popen(
            commande, cwd=dossier, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as serveur:
            try:
                return self._tour(serveur, dossier, entree)
            finally:
                if serveur.poll() is None:
                    serveur.kill()

    def _tour(self, serveur, dossier, entree):
        def envoyer(methode, params, identifiant=None):
            message = {"method": methode, "params": params}
            if identifiant is not None:
                message["id"] = identifiant
            serveur.stdin.write(json.dumps(message).encode() + b"\n")
            serveur.stdin.flush()

        def messages():
            fin = monotonic() + self.delai
            tampon = b""
            with selectors.DefaultSelector() as attente:
                attente.register(serveur.stdout, selectors.EVENT_READ)
                while attente.select(max(0, fin - monotonic())):
                    bloc = os.read(serveur.stdout.fileno(), 65536)
                    if not bloc:
                        raise RuntimeError("Codex Server App a fermé la connexion")
                    lignes = (tampon + bloc).split(b"\n")
                    tampon = lignes.pop()
                    for ligne in lignes:
                        yield json.loads(ligne)
                    if monotonic() >= fin:
                        break
            raise TimeoutError("Délai de décision Codex Server App dépassé")

        def reponse(flux, identifiant):
            for message in flux:
                if message.get("id") == identifiant:
                    if "error" in message:
                        raise RuntimeError(f"Codex Server App : {message['error'].get('message')}")
                    return message["result"]

        envoyer("initialize", {"clientInfo": {"name": "enrich_serp", "version": "1.0"}}, 1)
        flux = messages()
        reponse(flux, 1)
        envoyer("initialized", {})
        envoyer("thread/start", {
            "cwd": dossier, "ephemeral": True, "model": self.modele, "sandbox": "read-only",
            "approvalPolicy": "never", "baseInstructions": INSTRUCTIONS,
        }, 2)
        session = reponse(flux, 2)
        if session["model"] != self.modele:
            raise RuntimeError("Le modèle de rattachement chargé diffère du modèle demandé")
        fil = session["thread"]["id"]
        envoyer("turn/start", {
            "threadId": fil, "outputSchema": SCHEMA,
            "input": [{"type": "text", "text": json.dumps(entree, ensure_ascii=False), "text_elements": []}],
        }, 3)
        tour = reponse(flux, 3)["turn"]["id"]
        textes = []
        for message in flux:
            params = message.get("params", {})
            if params.get("threadId") != fil:
                continue
            if message.get("method") == "item/completed" and params.get("turnId") == tour:
                item = params["item"]
                if item.get("type") == "agentMessage":
                    textes.append(item["text"])
            if message.get("method") == "turn/completed" and params["turn"]["id"] == tour:
                resultat = params["turn"]
                if resultat["status"] != "completed" or not textes:
                    erreur = resultat.get("error") or {}
                    raise RuntimeError(erreur.get("message") or "Tour Codex Server App incomplet")
                return json.loads(textes[-1])
