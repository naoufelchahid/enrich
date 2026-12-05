"""Servir les commandes de collecte Kerix derrière le proxy HTTPS de recette."""
import argparse
import json
import logging
import sqlite3
from contextlib import closing
from http import HTTPStatus
from http.client import HTTPException
from pathlib import Path
from socketserver import ThreadingMixIn
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from wsgiref.simple_server import WSGIServer, make_server

from .campagne import texte
from .service import executer


class _SansRedirection(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _workspace_session(adresse, autorisation, ouvrir):
    type_jeton, _, jeton = autorisation.partition(" ")
    if type_jeton.lower() != "bearer" or not jeton or any(c.isspace() for c in jeton):
        return None
    query = "{ currentUser { currentWorkspace { id } currentUserWorkspace { id } } }"
    requete = Request(adresse, data=json.dumps({"query": query}).encode(),
                      headers={"Authorization": f"Bearer {jeton}", "Content-Type": "application/json"})
    try:
        with ouvrir(requete, timeout=10) as reponse:
            resultat = json.load(reponse)
    except HTTPError as erreur:
        erreur.close()
        if erreur.code in (401, 403):
            return None
        raise
    if resultat.get("errors"):
        return None
    utilisateur = (resultat.get("data") or {}).get("currentUser") or {}
    membre = (utilisateur.get("currentUserWorkspace") or {}).get("id")
    workspace = (utilisateur.get("currentWorkspace") or {}).get("id")
    return workspace if texte(membre) and texte(workspace) else None


def creer_application(journal, campagnes, *, origine_twenty, ouvrir_metadata=None, **adaptateurs):
    """Recevoir le JSON du formulaire et vérifier le jeton auprès du serveur Twenty configuré."""
    origine_twenty = origine_twenty.rstrip("/")
    url = urlsplit(origine_twenty)
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or origine_twenty != f"https://{url.netloc}"):
        raise ValueError("Une origine Twenty HTTPS est requise")
    adresse = origine_twenty + "/metadata"
    ouvrir = ouvrir_metadata if ouvrir_metadata is not None else build_opener(_SansRedirection()).open

    def application(env, start_response):
        origine = env.get("HTTP_ORIGIN")
        entetes = [("Cache-Control", "no-store"), ("Vary", "Origin")]
        # Le composant Twenty peut s'exécuter dans un worker d'origine opaque.
        if origine in (origine_twenty, "null"):
            entetes.append(("Access-Control-Allow-Origin", origine))

        def repondre(statut, contenu=None):
            if contenu is None:
                start_response(f"{statut} {HTTPStatus(statut).phrase}", entetes)
                return []
            corps = json.dumps(contenu).encode()
            start_response(f"{statut} {HTTPStatus(statut).phrase}", [
                *entetes, ("Content-Type", "application/json"), ("Content-Length", str(len(corps))),
            ])
            return [corps]

        def erreur(statut, message):
            return repondre(statut, {"message": message})

        if env["PATH_INFO"] != "/kerix":
            return erreur(404, "Route inconnue")
        if origine not in (None, origine_twenty, "null"):
            return erreur(403, "Origine non autorisée")
        methode = env["REQUEST_METHOD"]
        if methode == "OPTIONS":
            entetes.extend([("Access-Control-Allow-Methods", "POST, OPTIONS"),
                            ("Access-Control-Allow-Headers", "Authorization, Content-Type")])
            return repondre(204)
        if methode != "POST":
            entetes.append(("Allow", "POST, OPTIONS"))
            return erreur(405, "Méthode non autorisée")
        if env.get("CONTENT_TYPE", "").partition(";")[0].strip().lower() != "application/json":
            return erreur(415, "Corps JSON attendu")
        try:
            taille = int(env.get("CONTENT_LENGTH") or 0)
            if not 0 < taille <= 65536:
                return erreur(413, "Taille de commande invalide")
            commande = json.loads(env["wsgi.input"].read(taille))
        except (ValueError, RecursionError):
            return erreur(400, "Commande JSON invalide")
        if (not isinstance(commande, dict) or not texte(commande.get("identifiant"))
                or commande.get("action") not in ("lancer", "lire_couverture")):
            return erreur(400, "Identifiant et action de collecte attendus")
        try:
            workspace = _workspace_session(adresse, env.get("HTTP_AUTHORIZATION", ""), ouvrir)
        except (OSError, HTTPException, ValueError, AttributeError):
            return erreur(502, "La validation de la session Twenty est indisponible")
        if workspace is None:
            entetes.append(("WWW-Authenticate", "Bearer"))
            return erreur(401, "Session Twenty invalide ou expirée")
        identifiant = commande["identifiant"]
        configuration = campagnes.get(identifiant)
        if not configuration or configuration.get("mode") != "kerix" or configuration.get("workspace") != workspace:
            return erreur(403, "Campagne Kerix inaccessible dans ce workspace")
        if "workspace" in commande or "workspace_authentifie" in commande:
            return erreur(403, "Le workspace doit venir de la session Twenty")
        contexte = dict(configuration, identifiant=identifiant, workspace_authentifie=workspace, commande=commande)
        try:
            with closing(sqlite3.connect(journal)) as base:
                resultat = executer(base, contexte, **adaptateurs)
        except ValueError as cause:
            return erreur(400, str(cause))
        except Exception:
            logging.exception("Échec du traitement d’une commande Kerix")
            return erreur(500, "Le service Kerix est indisponible")
        return repondre(200, resultat)

    return application


class _ServeurConcurrent(ThreadingMixIn, WSGIServer):
    pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("campagnes", type=Path, help="Fichier JSON des campagnes autorisées par identifiant")
    parser.add_argument("--origine-twenty", required=True)
    parser.add_argument("--port", type=int, default=8081)
    arguments = parser.parse_args()
    campagnes = json.loads(arguments.campagnes.read_text(encoding="utf-8"))
    application = creer_application(arguments.journal, campagnes, origine_twenty=arguments.origine_twenty)
    with make_server("127.0.0.1", arguments.port, application, server_class=_ServeurConcurrent) as serveur:
        serveur.serve_forever()


if __name__ == "__main__":
    main()
