import base64
import json
import sqlite3
import time
from hmac import compare_digest
from typing import Literal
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


class BackfillRequest(BaseModel):
    workspace_id: str
    account_id: str
    displayed: dict[str, str] | None = None


class Resume(BaseModel):
    workspace_id: str
    generation: int


def create_app(settings=None, store=None, crm=None):
    from .crm import Twenty

    settings = settings or Settings.from_env()
    store = store or Store(settings.database_path)
    crm = crm or Twenty(settings)
    app = FastAPI()
    from .prospection.api import monter
    monter(app, settings, store)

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

    @app.post("/v1/campaigns/{campaign}/resume-import")
    def resume(campaign: UUID, body: Resume, authorization: str = Header(default="")):
        if not compare_digest(
            authorization.encode(), ("Bearer " + settings.service_secret).encode()
        ):
            raise HTTPException(401)
        if body.workspace_id != settings.workspace_id:
            raise HTTPException(403)
        identifier = str(campaign)
        try:
            if not crm.verify(body.workspace_id, identifier):
                raise HTTPException(404)
        except PermissionError:
            raise HTTPException(403)
        status, row = store.resume_import(
            body.workspace_id,
            identifier,
            body.generation,
            settings.work_dir / identifier,
        )
        if status >= 400:
            raise HTTPException(status)
        return JSONResponse(
            {
                "campaign_id": identifier,
                "generation": row["generation"],
                "state": row["state"],
            },
            status,
        )

    @app.post("/v1/records/{kind}/{record_id}/backfill")
    def correct_record(
        kind: Literal["people", "companies"],
        record_id: UUID,
        body: BackfillRequest,
        authorization: str = Header(default=""),
        x_twenty_token: str = Header(default=""),
    ):
        from .backfill import backfill, evidence

        if not compare_digest(
            authorization.encode(), ("Bearer " + settings.service_secret).encode()
        ):
            raise HTTPException(401)
        if (body.workspace_id, body.account_id) != (
            settings.workspace_id,
            settings.account_id,
        ) or not x_twenty_token:
            raise HTTPException(403)
        # Core validates the signature. Bind its authenticated token to the same
        # workspace and member as the service request before loading local evidence.
        try:
            claims = json.loads(
                base64.urlsafe_b64decode(x_twenty_token.split(".")[1] + "===")
            )
            if (
                claims["workspaceId"] != body.workspace_id
                or claims["userWorkspaceId"] != body.account_id
            ):
                raise HTTPException(403)
        except (IndexError, KeyError, ValueError, TypeError):
            raise HTTPException(403)
        # Core enforces the calling member's record permissions on reads and writes.
        headers = {"Authorization": "Bearer " + x_twenty_token}
        singular = "person" if kind == "people" else "company"
        operation = "updatePeople" if kind == "people" else "updateCompanies"

        def checked(response):
            if response.status_code in (401, 403, 404):
                raise HTTPException(response.status_code)
            response.raise_for_status()
            return response.json()["data"]

        record = checked(crm.client.get(f"{kind}/{record_id}", headers=headers))[
            singular
        ]
        if record.get("id") != str(record_id):
            raise HTTPException(403)
        rows = evidence(store, settings, body.workspace_id, kind, str(record_id))

        def write(field, value, previous):
            model = "Person" if kind == "people" else "Company"
            query = (
                f"mutation($filter:{model}FilterInput!, $data:{model}UpdateInput!)"
                f"{{ {operation}(filter:$filter, data:$data) {{ id }} }}"
            )
            predicate = {"is": "NULL"} if previous is None else {"eq": ""}
            response = crm.client.post(
                settings.twenty_url.rstrip("/") + "/graphql",
                headers=headers,
                json={
                    "query": query,
                    "variables": {
                        # Twenty requires an explicit conjunction to scope the write.
                        "filter": {
                            "and": [{"id": {"eq": str(record_id)}}, {field: predicate}]
                        },
                        "data": {field: value},
                    },
                },
            )
            if response.status_code in (401, 403):
                raise HTTPException(response.status_code)
            response.raise_for_status()
            result = response.json()
            if result.get("errors"):
                codes = {
                    error.get("extensions", {}).get("code")
                    for error in result["errors"]
                }
                raise HTTPException(
                    403 if codes & {"FORBIDDEN", "UNAUTHORIZED"} else 502
                )
            return any(row["id"] == str(record_id) for row in result["data"][operation])

        try:
            version = crm.client.get(
                settings.twenty_url.rstrip("/") + "/client-config", headers=headers
            )
            version.raise_for_status()
            conditional = version.json().get("appVersion") in ("2.26.0", "v2.26.0")
        except (httpx.HTTPError, ValueError, AttributeError):
            conditional = False
        return backfill(
            kind,
            record,
            rows,
            body.displayed,
            write if conditional else None,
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
            if body.get("verify") is True:
                from .import_verification import verify_import

                return verify_import(
                    store,
                    crm,
                    auth,
                    settings.work_dir / str(campaign),
                    settings.reconcile_max_interval,
                )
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
            return {"outcome": importer.contact(*auth, row, body.get("source_rank"))}
        except PermissionError:
            raise HTTPException(403)
        except BlockingIOError:
            return JSONResponse({"code": "run_start_pending"}, 503)
        except (Unconfirmed, httpx.HTTPError):
            return JSONResponse({"code": "import_unconfirmed"}, 503)

    return app
