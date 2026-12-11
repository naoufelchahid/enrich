import sqlite3
import time
from hmac import compare_digest
from uuid import UUID

import httpx
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .config import Settings
from .criteria import CriteriaError, validate
from .storage import Store


class Launch(BaseModel):
    workspace_id: str
    campaign_id: UUID
    criteria: dict


def create_app(settings=None, store=None, crm=None):
    from .crm import Twenty

    settings = settings or Settings.from_env()
    store = store or Store(settings.database_path)
    crm = crm or Twenty(settings)
    app = FastAPI()

    @app.post("/v1/campaigns")
    def launch(body: Launch, authorization: str = Header(default="")):
        if not compare_digest(
            authorization.encode(), ("Bearer " + settings.service_secret).encode()
        ):
            raise HTTPException(401)
        ws, campaign = body.workspace_id, str(body.campaign_id)
        if ws != settings.workspace_id:
            raise HTTPException(403)
        try:
            criteria = validate(body.criteria)
        except CriteriaError as exc:
            return JSONResponse({"errors": exc.errors}, 422)
        try:
            if not crm.verify(ws, campaign):
                raise HTTPException(404)
            status, row = store.admit(ws, campaign, criteria, time.time())
        except PermissionError:
            raise HTTPException(403)
        except (httpx.HTTPError, TimeoutError, sqlite3.Error):
            try:
                refused = store.refuse(ws, campaign)
            except sqlite3.Error:
                refused = False
            return JSONResponse({"code": "admission_refused"} if refused else {}, 503)
        if status == 409:
            raise HTTPException(409)
        return JSONResponse(
            {"campaign_id": campaign, "state": row["state"], "run_id": row["run_id"]},
            status,
        )

    from .import_service import ImportService, Unconfirmed

    importer = ImportService(store, crm)

    @app.post("/internal/campaigns/{campaign}/import")
    def import_contact(
        campaign: UUID, body: dict, authorization: str = Header(default="")
    ):
        token = authorization[7:] if authorization.startswith("Bearer ") else ""
        auth = settings.workspace_id, str(campaign), token
        try:
            with store.transaction() as db:
                store.authorized(db, *auth)
            if body.get("summary") is True:
                return store.totals(auth)
            row = body.get("row", {})
            if (
                not isinstance(row, dict)
                or not isinstance(row.get("email"), str)
                or not row["email"].strip()
            ):
                raise HTTPException(422)
            if body.get("key") != "email:" + row["email"].strip().casefold():
                raise HTTPException(422)
            return {"outcome": importer.contact(*auth, row)}
        except PermissionError:
            raise HTTPException(403)
        except BlockingIOError:
            return JSONResponse({"code": "run_start_pending"}, 503)
        except (Unconfirmed, httpx.HTTPError):
            return JSONResponse({"code": "import_unconfirmed"}, 503)

    return app
