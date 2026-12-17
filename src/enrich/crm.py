import json
from datetime import UTC, datetime

import httpx


class ValidationRefusal(Exception):
    """Le CRM a rejeté définitivement le corps de cette écriture."""


class Twenty:
    def __init__(self, settings):
        self.settings = settings
        self.client = httpx.Client(
            base_url=settings.twenty_url.rstrip("/") + "/rest/",
            headers={"Authorization": "Bearer " + settings.twenty_api_key},
        )

    def verify(self, workspace, campaign):
        if workspace != self.settings.workspace_id:
            raise PermissionError
        response = self.client.get(f"sectorCampaigns/{campaign}")
        if response.status_code == 403:
            raise PermissionError
        if response.status_code == 404:
            return False
        response.raise_for_status()
        record = response.json()["data"]["sectorCampaign"]
        if (
            record["authorizedAccount"] != self.settings.account_id
            or record["id"] != campaign
        ):
            raise PermissionError
        return True

    def project(self, workspace, campaign, snapshot):
        if workspace != self.settings.workspace_id:
            raise PermissionError
        fields = {
            "campaignState": snapshot["state"],
            "failureReason": snapshot.get("reason"),
            "runId": snapshot.get("run_id"),
            "failedStage": snapshot.get("failedStage"),
        }
        if "recovery" in snapshot:
            fields["importRecovery"] = dict(
                snapshot["recovery"],
                generation=snapshot["generation"],
                checks=snapshot.get("checks", snapshot["recovery"].get("checks", 0)),
            )
        labels = {
            "suspended": "Import suspendu",
            "queued": "En attente",
            "starting": "Démarrage en cours",
            "running": "En cours",
            "reconciling": "En échec — réconciliation en cours",
            "failed": "En échec",
            "succeeded": "Terminée",
            "partial": "Terminée avec erreurs d’import",
        }
        fields["displayState"] = labels[snapshot["state"]]
        if (
            snapshot["state"] == "suspended"
            and snapshot.get("recovery", {}).get("recoverable") is not False
        ):
            fields["displayState"] = "Import interrompu · reprise possible"
        if snapshot["state"] in ("suspended", "partial") and not fields["failedStage"]:
            fields["failedStage"] = "importation"
        if snapshot.get("reason") == "launch":
            fields["displayState"] = "Échec au lancement"
        elif snapshot["state"] == "queued" and snapshot.get("reason"):
            fields["displayState"] = (
                "En attente — réconciliation de la campagne précédente"
            )
        for source, target in [
            ("accepted", "acceptedAt"),
            ("started", "startedAt"),
            ("finished", "finishedAt"),
            ("archived_at", "archivedAt"),
        ]:
            if snapshot.get(source) is not None:
                fields[target] = datetime.fromtimestamp(
                    snapshot[source], UTC
                ).isoformat()
        fields["retentionState"] = snapshot.get("retention") or (
            "Conservée"
            if snapshot.get("archived_at") is not None
            else "Aucune archive publiée"
        )
        for field in ("counters", "createdPeople"):
            if field in snapshot:
                fields[field] = snapshot[field]
        # Le filtre s'applique au serveur, même si une ancienne requête arrive tard.
        version = snapshot["projectionVersion"]
        fields["projectionVersion"] = version
        condition = f"and(id[eq]:{campaign},or(projectionVersion[is]:NULL,projectionVersion[lt]:{version}))"
        response = self.client.patch(
            "sectorCampaigns", params={"filter": condition}, json=fields
        )
        response.raise_for_status()
        if not response.json().get("data", {}).get("updateSectorCampaigns"):
            current = self.client.get(f"sectorCampaigns/{campaign}")
            current.raise_for_status()
            if (
                current.json()["data"]["sectorCampaign"].get("projectionVersion") or 0
            ) < version:
                raise httpx.RequestError("Projection Twenty non confirmée")

    def records(self, kind):
        params = {"limit": 60}
        seen = set()
        while True:
            response = self.client.get(kind, params=params)
            response.raise_for_status()
            page = response.json()
            data = page.get("data") if isinstance(page, dict) else None
            rows = data.get(kind) if isinstance(data, dict) else None
            if not isinstance(rows, list) or any(
                not isinstance(row, dict) or not row.get("id") for row in rows
            ):
                raise httpx.DecodingError("Liste Twenty incomplète")
            info = page.get("pageInfo")
            if not isinstance(info, dict) or not isinstance(
                info.get("hasNextPage"), bool
            ):
                raise httpx.DecodingError("Pagination Twenty incomplète")
            yield from rows
            if not info["hasNextPage"]:
                return
            cursor = info.get("endCursor")
            if not isinstance(cursor, str) or not cursor or cursor in seen:
                raise httpx.DecodingError("Pagination Twenty bloquée")
            seen.add(cursor)
            params["starting_after"] = cursor

    def find(self, kind, payload):
        fallback = None
        for record in self.records(kind):
            if kind == "people":
                if email_key(record) == email_key(payload):
                    return record["id"]
                continue
            domain, uid = company_identity(payload)
            stored_domain, stored_uid = company_identity(record)
            if domain and stored_domain == domain:
                return record["id"]
            if uid and uid == stored_uid and fallback is None:
                fallback = record["id"]
        return fallback

    def confirm(self, kind, identity, payload):
        response = self.client.get(f"{kind}/{identity}")
        if response.status_code == 404:
            return False
        response.raise_for_status()
        record = response.json()["data"]["person" if kind == "people" else "company"]
        if record["id"] != identity:
            return False
        if kind == "people":
            return email_key(record) == email_key(payload)
        domain, uid = company_identity(payload)
        stored_domain, stored_uid = company_identity(record)
        return bool((domain and domain == stored_domain) or (uid and uid == stored_uid))

    def inspect_write(self, kind, reserved, payload):
        def match(record):
            if kind == "people":
                same = email_key(record) == email_key(payload)
                return same, same
            pairs = [
                (a, b)
                for a, b in zip(company_identity(record), company_identity(payload))
                if a and b
            ]
            return any(a == b for a, b in pairs), bool(pairs) and all(
                a == b for a, b in pairs
            )

        try:
            response = self.client.get(f"{kind}/{reserved}")
            if response.status_code != 404:
                response.raise_for_status()
                record = response.json()["data"][
                    "person" if kind == "people" else "company"
                ]
                return (
                    ("created", reserved)
                    if record["id"] == reserved and match(record)[1]
                    else ("uncertain", None)
                )
            candidates = {}
            for record in self.records(kind):
                related, compatible = match(record)
                if related:
                    candidates[record["id"]] = compatible
        except (KeyError, ValueError, TypeError, httpx.DecodingError):
            return "uncertain", None
        if len(candidates) == 1 and all(candidates.values()):
            identity = next(iter(candidates))
            return ("created" if identity == reserved else "existing"), identity
        return ("uncertain" if candidates else "absent"), None

    def create(self, kind, identity, payload):
        body = dict(payload, id=identity)
        response = self.client.post(kind, json=body)
        phone_field = (
            "apifyCompanyPhone" if kind == "companies" else "apifyMobileNumber"
        )
        if response.status_code == 400 and "phones" in body and phone_field in body:
            messages = response.json().get("messages")
            number = body["phones"].get("primaryPhoneNumber")
            missing_field = kind == "companies" and messages == [
                'Object company doesn\'t have any "phones" field.'
            ]
            if missing_field or messages == [
                f"Provided phone number is invalid {number}"
            ]:
                # Keep the source value and retry the rejected POST with the reserved ID.
                del body["phones"]
                response = self.client.post(kind, json=body)
        if response.status_code in (400, 422):
            # A synchronous validation refusal is proof for this particular POST.
            # Duplicate-ID and ambiguous errors require a read by stable ID.
            error = response.json()
            messages = error.get("messages", [])
            if (
                error.get("error") == "BadRequestException"
                and messages
                and all(
                    isinstance(message, str)
                    and message.startswith("Invalid ")
                    and " for " in message
                    for message in messages
                )
            ):
                raise ValidationRefusal(" · ".join(messages))
        response.raise_for_status()
        name = "createPerson" if kind == "people" else "createCompany"
        if response.json()["data"][name]["id"] != identity:
            raise ValueError("Identifiant CRM non confirmé")
        return "created"


def email_key(payload):
    return ((payload.get("emails") or {}).get("primaryEmail") or "").strip().casefold()


def company_identity(payload):
    from urllib.parse import urlsplit

    link = (payload.get("domainName") or {}).get("primaryLinkUrl") or ""
    value = link.strip()
    hostname = urlsplit(value if "://" in value else "//" + value).hostname or ""
    raw = payload.get("sectorCompanySource") or {}
    return hostname.lower().rstrip("."), str(
        payload.get("sectorLinkedinUid") or raw.get("company_linkedin_uid") or ""
    ).strip()


PERSON_FIELDS = [
    "first_name",
    "last_name",
    "email",
    "personal_email",
    "mobile_number",
    "full_name",
    "job_title",
    "linkedin",
    "company_name",
    "company_website",
    "functional_level",
    "city",
    "state",
    "country",
    "headline",
    "seniority_level",
]
COMPANY_FIELDS = [
    "company_name",
    "company_size",
    "industry",
    "company_website",
    "company_linkedin",
    "company_linkedin_uid",
    "company_founded_year",
    "company_domain",
    "company_phone",
    "company_street_address",
    "company_full_address",
    "company_state",
    "company_city",
    "company_country",
    "company_postal_code",
    "keywords",
    "company_description",
    "company_annual_revenue",
    "company_annual_revenue_clean",
    "company_total_funding",
    "company_total_funding_clean",
    "company_technologies",
]


# The legacy People snapshot also includes the employer name and website.
SOURCE_KEYS = {
    "people": [
        key for key in PERSON_FIELDS if key not in ("company_name", "company_website")
    ],
    "companies": COMPANY_FIELDS,
}


def source_field(key):
    return "apify" + "".join(word.title() for word in key.split("_"))


def source_text(value):
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


QUALIFICATION_FIELDS = {
    "people": {"city": "city"},
    "companies": {"industry": "activitySector", "company_size": "sectorCompanySize"},
}


def map_record(row, kind, campaign=None):
    from .run_data import present

    person = kind == "people"
    source = {
        key: row[key]
        for key in (PERSON_FIELDS if person else COMPANY_FIELDS)
        if present(row.get(key))
    }
    if person:
        payload = {
            "sectorPersonSource": source,
        }
        if "email" in source:
            payload["emails"] = {"primaryEmail": source["email"].strip().casefold()}
        name = {
            target: source[key]
            for key, target in (("first_name", "firstName"), ("last_name", "lastName"))
            if key in source
        }
        if name:
            payload["name"] = name
        if "personal_email" in source:
            payload.setdefault("emails", {})["additionalEmails"] = [
                source["personal_email"]
            ]
        if "job_title" in source:
            payload["jobTitle"] = source["job_title"]
        if "mobile_number" in source:
            payload["phones"] = {"primaryPhoneNumber": str(source["mobile_number"])}
    else:
        payload = {"sectorCompanySource": source}
        if "company_phone" in source:
            payload["phones"] = {"primaryPhoneNumber": str(source["company_phone"])}
        if "company_linkedin_uid" in source:
            payload["sectorLinkedinUid"] = str(source["company_linkedin_uid"]).strip()
        if "company_name" in source:
            payload["name"] = source["company_name"]
        if "company_domain" in source:
            payload["domainName"] = {
                "primaryLinkUrl": source["company_domain"].strip().lower().rstrip(".")
            }
        address = {
            target: source[key]
            for key, target in (
                ("company_street_address", "addressStreet1"),
                ("company_city", "addressCity"),
                ("company_state", "addressState"),
                ("company_postal_code", "addressPostcode"),
                ("company_country", "addressCountry"),
            )
            if key in source
        }
        if address:
            payload["address"] = address
    linkedin = source.get("linkedin" if person else "company_linkedin")
    if linkedin:
        payload["linkedinLink"] = {"primaryLinkUrl": linkedin}
    for source_key, field in QUALIFICATION_FIELDS[kind].items():
        if source_key in source:
            payload[field] = str(source[source_key])
    for key in SOURCE_KEYS[kind]:
        if key in source:
            payload[source_field(key)] = source_text(source[key])
    if campaign:
        payload["sectorOriginId"] = campaign
    return payload
