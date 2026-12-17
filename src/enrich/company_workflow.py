"""Protège les liens explicites lors de la configuration d'un workspace Twenty 2.26."""

import os
from copy import deepcopy
from uuid import UUID, uuid5

import httpx

# Identifiant du workflow standard, dérivé par Twenty de l'identifiant du workspace.
PREFILL_NAMESPACE = UUID("8b213cac-a68b-4ffe-817a-3ec994e9932d")
COMPANY_PATH = "{{trigger.properties.after.companyId}}"


def protect_trigger(trigger, field_id):
    """Conserve les filtres natifs et limite l'association aux personnes sans entreprise."""
    protected = deepcopy(trigger)
    settings = protected["settings"]
    if settings.get("eventName") != "person.upserted":
        raise ValueError(
            "Déclencheur personnalisé : vérifier sa configuration dans Twenty."
        )
    condition = settings["filter"]
    groups = condition["stepFilterGroups"]
    if len(groups) != 1 or groups[0]["logicalOperator"] != "AND":
        raise ValueError(
            "Groupes personnalisés : vérifier leur configuration dans Twenty."
        )
    filters = condition["stepFilters"]
    group_id = groups[0]["id"]
    guard = {
        "type": "RELATION",
        "operand": "IS_EMPTY",
        "stepOutputKey": COMPANY_PATH,
        "fieldMetadataId": field_id,
        "stepFilterGroupId": group_id,
    }
    if not any(all(item.get(k) == v for k, v in guard.items()) for item in filters):
        filters.append(
            {
                **guard,
                "value": "",
                "id": str(uuid5(UUID(group_id), COMPANY_PATH)),
                "positionInStepFilterGroup": max(
                    (f.get("positionInStepFilterGroup", 0) for f in filters), default=-1
                )
                + 1,
            }
        )
    return protected


def configure(client, workspace):
    params = {"limit": 100}
    while True:
        response = client.get("rest/metadata/objects", params=params)
        response.raise_for_status()
        page = response.json()
        person = next((o for o in page["data"] if o["nameSingular"] == "person"), None)
        if person:
            break
        info = page["pageInfo"]
        if not info["hasNextPage"] or info["endCursor"] == params.get("starting_after"):
            raise ValueError("Métadonnées Person introuvables.")
        params["starting_after"] = info["endCursor"]
    if person["workspaceId"] != workspace:
        raise ValueError("Le jeton et le workspace configuré ne correspondent pas.")
    workflow_id = str(uuid5(PREFILL_NAMESPACE, f"createCompanyWorkflow:{workspace}"))
    response = client.get(f"rest/workflows/{workflow_id}")
    if response.status_code == 404:
        return "Workflow standard absent."
    response.raise_for_status()
    workflow = response.json()["data"]["workflow"]
    if "ACTIVE" not in (workflow.get("statuses") or []):
        return "Workflow standard inactif."
    active = workflow["lastPublishedVersionId"]

    def graphql(query, variables):
        response = client.post("graphql", json={"query": query, "variables": variables})
        response.raise_for_status()
        data = response.json()
        if data.get("errors"):
            raise ValueError(data["errors"][0]["message"])
        return next(iter(data["data"].values()))

    query = "query($id: UUID!) { workflowVersionContent(workflowVersionId: $id) { trigger } }"
    original = graphql(query, {"id": active})["trigger"]
    field_id = next(f["id"] for f in person["fields"] if f["name"] == "company")
    protected = protect_trigger(original, field_id)
    if original == protected:
        return "Rattachements explicites déjà protégés."
    if "DRAFT" in workflow["statuses"]:
        raise ValueError(
            "Un brouillon existe déjà sur ce workflow. Conserver les modifications du brouillon dans Twenty."
        )
    draft = graphql(
        "mutation($input: CreateDraftFromWorkflowVersionInput!) { createDraftFromWorkflowVersion(input: $input) { id } }",
        {"input": {"workflowId": workflow_id, "workflowVersionIdToCopy": active}},
    )["id"]
    graphql(
        "mutation($input: UpdateWorkflowVersionTriggerInput!) { updateWorkflowVersionTrigger(input: $input) { trigger } }",
        {"input": {"workflowVersionId": draft, "trigger": protected}},
    )
    if graphql(query, {"id": draft})["trigger"] != protected:
        raise ValueError("Condition de rattachement absente du brouillon.")
    graphql(
        "mutation($id: UUID!) { activateWorkflowVersion(workflowVersionId: $id) }",
        {"id": draft},
    )
    published = client.get(f"rest/workflows/{workflow_id}")
    published.raise_for_status()
    if published.json()["data"]["workflow"]["lastPublishedVersionId"] != draft:
        raise ValueError("Publication du workflow non confirmée.")
    return "Workflow publié avec la condition « entreprise vide »."


if __name__ == "__main__":
    token = (
        os.environ.get("TWENTY_WORKFLOW_MEMBER_TOKEN") or os.environ["TWENTY_API_KEY"]
    )
    with httpx.Client(
        base_url=os.environ["TWENTY_API_URL"].rstrip("/") + "/",
        headers={"Authorization": f"Bearer {token}"},
        timeout=60,
    ) as client:
        print(configure(client, os.environ["ENRICH_WORKSPACE_ID"]))
