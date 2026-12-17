"""FR-020 compares every source cell, including rows excluded before import."""

import json
from pathlib import Path

import pytest

from enrich.crm import map_record

ROOT = Path(__file__).resolve().parents[2]
ROWS = json.loads(
    next(
        (ROOT / "prompt documentation " / "001").glob("dataset_leads-finder_*.json")
    ).read_text()
)
PEOPLE = [
    "first_name",
    "last_name",
    "full_name",
    "email",
    "personal_email",
    "mobile_number",
    "linkedin",
    "job_title",
    "headline",
    "seniority_level",
    "functional_level",
    "city",
    "state",
    "country",
]
COMPANIES = [
    "company_name",
    "company_website",
    "company_domain",
    "company_linkedin",
    "company_linkedin_uid",
    "company_phone",
    "industry",
    "company_size",
    "company_founded_year",
    "company_description",
    "company_technologies",
    "keywords",
    "company_street_address",
    "company_full_address",
    "company_city",
    "company_state",
    "company_postal_code",
    "company_country",
    "company_annual_revenue",
    "company_annual_revenue_clean",
    "company_total_funding",
    "company_total_funding_clean",
]


@pytest.mark.parametrize("row", ROWS, ids=[f"row-{i + 1}" for i in range(len(ROWS))])
def test_source_cells_match_raw_row(row):
    assert len(ROWS) == 29
    for kind, keys in (("people", PEOPLE), ("companies", COMPANIES)):
        record = map_record(row, kind)
        for key in keys:
            field = "apify" + "".join(word.title() for word in key.split("_"))
            expected = row.get(key)
            assert record.get(field) == (
                str(expected) if expected is not None else None
            ), key


def test_source_and_normalized_values_are_distinct():
    row = {
        "email": " A@EXAMPLE.ORG ",
        "company_domain": " Firm.TEST. ",
        "city": "Rabat",
        "company_city": "Fès",
        "company_total_funding": "1500000",
        "company_total_funding_clean": "1.5M",
    }
    person = map_record(row, "people")
    company = map_record(row, "companies")
    assert person["apifyEmail"] == row["email"]
    assert person["emails"]["primaryEmail"] == "a@example.org"
    assert company["apifyCompanyDomain"] == row["company_domain"]
    assert company["domainName"]["primaryLinkUrl"] == "firm.test"
    assert person["city"] == "Rabat"
    assert company["address"]["addressCity"] == "Fès"
    assert company["apifyCompanyTotalFunding"] == "1500000"
    assert company["apifyCompanyTotalFundingClean"] == "1.5M"


def test_explicit_backfill_of_legacy_source_fields():
    from enrich.backfill import backfill

    record = {
        "sectorPersonSource": {"city": "Rabat", "full_name": "Contact A"},
        "apifyCity": "Casablanca",
    }
    applied = {}

    def write(field, value, previous):
        assert previous is None
        applied[field] = value
        return True

    preview = backfill("people", record, [], write=write)
    assert preview["fields"]["apifyFullName"]["status"] == "proposé"
    result = backfill("people", record, [], {"apifyFullName": "Contact A"}, write)
    assert result["modified"] == 1
    assert applied == {"apifyFullName": "Contact A"}
    assert result["fields"]["apifyCity"]["status"] == "déjà renseigné"


def test_company_phone_on_workspace_without_optional_business_field():
    import httpx

    from enrich.crm import Twenty

    writes = []

    def post(request):
        payload = json.loads(request.content)
        writes.append(payload)
        if "phones" in payload:
            return httpx.Response(
                400,
                json={
                    "error": "BadRequestException",
                    "messages": ['Object company doesn\'t have any "phones" field.'],
                },
            )
        return httpx.Response(
            201, json={"data": {"createCompany": {"id": payload["id"]}}}
        )

    crm = Twenty.__new__(Twenty)
    with httpx.Client(
        base_url="http://twenty.test", transport=httpx.MockTransport(post)
    ) as crm.client:
        company = map_record({"company_phone": "+212 123456789"}, "companies")
        assert crm.create("companies", "same-reservation", company) == "created"
    assert len(writes) == 2
    assert writes[1] == {k: v for k, v in writes[0].items() if k != "phones"}
    assert writes[1]["apifyCompanyPhone"] == "+212 123456789"


@pytest.mark.parametrize(
    ("kind", "key", "field", "result"),
    [
        ("companies", "company_phone", "apifyCompanyPhone", "createCompany"),
        ("people", "mobile_number", "apifyMobileNumber", "createPerson"),
    ],
)
def test_invalid_business_phone_preserves_source_and_reservation(
    kind, key, field, result
):
    import httpx
    from enrich.crm import Twenty

    writes = []

    def post(request):
        body = json.loads(request.content)
        writes.append(body)
        if "phones" in body:
            return httpx.Response(
                400,
                json={
                    "error": "Error",
                    "messages": ["Provided phone number is invalid Not Available"],
                },
            )
        return httpx.Response(201, json={"data": {result: {"id": body["id"]}}})

    crm = Twenty.__new__(Twenty)
    with httpx.Client(
        base_url="http://twenty.test", transport=httpx.MockTransport(post)
    ) as crm.client:
        payload = map_record({key: "Not Available", "email": "a@example.test"}, kind)
        assert crm.create(kind, "same-reservation", payload) == "created"
    assert writes[1] == {k: v for k, v in writes[0].items() if k != "phones"}
    assert writes[1][field] == "Not Available"
