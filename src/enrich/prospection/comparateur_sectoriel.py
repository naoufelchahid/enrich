"""Comparateur local. Aucun accès aux fonctions de lancement ou de dépôt."""

import json
import os
import sqlite3
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .catalogue_fixe import ACTIF, DOSSIER, catalogue_fixe, valider_selection
from .ressources_brouillons import version

ORIGINE = "http://127.0.0.1:18747"
RACINE = Path(__file__).resolve().parents[3]


def application(dossier):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
    actif = dossier / ACTIF

    @app.get("/")
    def accueil():
        return FileResponse(
            RACINE / DOSSIER / "comparateur.html",
            headers={"X-Frame-Options": "DENY", "Cache-Control": "no-store"},
        )

    @app.get("/catalogue")
    def lire():
        return {
            **catalogue_fixe(RACINE, version(RACINE)),
            "actif": json.loads(actif.read_text()) if actif.exists() else None,
        }

    @app.post("/activer")
    async def activer(request: Request):
        if (
            request.headers.get("origin") != ORIGINE
            or request.headers.get("content-type") != "application/json"
        ):
            raise HTTPException(403)
        choix = await request.json()
        try:
            ids = valider_selection(catalogue_fixe(RACINE, version(RACINE)), choix)
        except (TypeError, ValueError, KeyError) as exc:
            raise HTTPException(422, "Sélection vide ou périmée.") from exc
        with sqlite3.connect(
            f"file:{dossier / 'queue.sqlite'}?mode=ro", uri=True
        ) as db:
            for (etat,) in db.execute("SELECT etat FROM campagnes_brouillons"):
                plan = json.loads(etat)
                if plan["actif"] or plan.get("en_cours"):
                    raise HTTPException(409, "Attendez la fin de la campagne en cours.")
        with NamedTemporaryFile("w", dir=dossier, delete=False) as f:
            json.dump({"revision": choix["revision"], "ids": ids}, f)
        os.replace(f.name, actif)
        return {"nombre": len(ids)}

    return app


if __name__ == "__main__":
    import uvicorn
    from dotenv import dotenv_values

    from enrich.config import Settings

    settings = Settings.from_env(dotenv_values(RACINE / ".env"))
    uvicorn.run(application(settings.data_dir), host="127.0.0.1", port=18747)
