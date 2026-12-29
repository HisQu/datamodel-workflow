"""Process authoring over HTTP (authoring-ui AU-9): the step catalogue the forms offer, and
validation of a draft with the same problems the MCP tool `validate_definition` reports.
Fictional people and definitions only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.api.mcp.tools.registry import MCP_TOOLS
from dmw.threads.preparation.step_catalogue.catalogue import BUILTIN_TOOLS
from tests.content.fictional_definitions import ANNOTATION_PROMPT, annotation_step
from tests.content.mongo_support import (
    SETUP_TOKEN,
    mongo_test_settings,
    release_test_database,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration

ADMINISTRATOR_EMAIL: Final = "ada.fictional@example.invalid"
PASSWORD: Final = "correct horse battery staple"  # noqa: S105 - fictional
MISSING_ITEM: Final = "01a15428-0000-7000-8000-000000000001"
MISSING_PROMPT_VERSION: Final = f"{MISSING_ITEM}@{'1' * 40}"


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


def _project(client: TestClient) -> tuple[str, dict[str, str]]:
    created = client.post(
        "/api/accounts/first-administrator",
        json={
            "setup_token": SETUP_TOKEN,
            "email": ADMINISTRATOR_EMAIL,
            "password": PASSWORD,
            "display_name": "Ada Fictional",
        },
    )
    assert created.status_code == 201, created.text
    session = client.post(
        "/api/accounts/sessions",
        json={"email": ADMINISTRATOR_EMAIL, "password": PASSWORD, "transport": "bearer"},
    )
    assert session.status_code == 201, session.text
    headers = {"Authorization": f"Bearer {session.json()['session_token']}"}
    project = client.post("/api/projects", json={"name": "Fictional project"}, headers=headers)
    assert project.status_code == 201, project.text
    return project.json()["id"], headers


def test_the_step_catalogue_lists_what_steps_may_name(client: TestClient) -> None:
    project_id, headers = _project(client)

    catalogue = client.get(f"/api/projects/{project_id}/content/step-catalogue", headers=headers)
    anonymous = client.get(f"/api/projects/{project_id}/content/step-catalogue")

    assert catalogue.status_code == 200, catalogue.text
    assert anonymous.status_code == 401
    body = catalogue.json()
    selectors = {selector["kind"]: selector for selector in body["selectors"]}
    assert [entry["version"] for entry in selectors["ontology_terms"]["versions"]] == [1, 2, 3]
    assert selectors["item"]["versions"] == [
        {"version": 1, "value_kind": "item", "renders_text": True}
    ]
    assert "label_list" in selectors["label_list"]["definition_schema"]["properties"]
    assert "text_units" in body["value_kinds"]
    tools = {tool["name"]: tool for tool in body["dmw_tools"]}
    assert set(tools) == set(MCP_TOOLS)
    assert tools["submit_annotations"]["submits"] == "annotations"
    assert tools["submit_annotations"]["title"] == "Submit annotations"
    german = client.get(
        f"/api/projects/{project_id}/content/step-catalogue",
        headers={**headers, "Accept-Language": "de-AT,de;q=0.9"},
    ).json()
    in_german = {tool["name"]: tool["title"] for tool in german["dmw_tools"]}
    assert in_german["submit_annotations"] == "Annotationen einreichen"
    assert tools["search_reference_vocabularies"]["resource"] == "reference_vocabularies"
    assert tools["propose_change_set"]["writes"] is True
    assert tools["read_term_cards"]["writes"] is False
    assert (
        tools["validate_definition"]["description"] == MCP_TOOLS["validate_definition"].description
    )
    builtin = {tool["reference"]: tool for tool in body["builtin_tools"]}
    assert set(builtin) == {str(reference) for reference in BUILTIN_TOOLS}
    assert builtin["builtin:run_checks@1"]["interface"]["outputs"] == {"report": "check_report"}
    flag_unused = builtin["builtin:flag_unused_memories@1"]["interface"]
    assert flag_unused["outputs"] == {"report": "text"}
    assert flag_unused["parameters"]["stale_after_days"]["default"] == 90
    methods = {
        (method["method"], method["version"]): method for method in body["compaction_methods"]
    }
    assert methods[("fit_to_budget", 1)]["parameters_schema"]["required"] == [
        "maximum_input_tokens",
        "reduce_in_order",
    ]


def test_the_bound_reference_vocabularies_need_read_rights_and_content(
    client: TestClient,
) -> None:
    project_id, headers = _project(client)
    path = f"/api/projects/{project_id}/content/reference-vocabularies"

    anonymous = client.get(path)
    empty = client.get(path, headers=headers)

    assert anonymous.status_code == 401
    # As every content read: a project without content has no version to read the role at.
    assert empty.status_code == 404, empty.text
    assert empty.json()["details"]["resource_kind"] == "project_content"


def test_the_capability_vocabulary_is_the_configured_one(client: TestClient) -> None:
    project_id, headers = _project(client)

    response = client.get(
        f"/api/projects/{project_id}/content/capability-vocabulary", headers=headers
    )

    assert response.status_code == 200, response.text
    by_key = {entry["key"]: entry for entry in response.json()["capabilities"]}
    assert by_key["context_tokens"]["type"] == "integer"
    assert by_key["skills"]["met_by_any"] == ["native_skills", "tools"]


def test_a_draft_is_validated_without_being_saved(client: TestClient) -> None:
    project_id, headers = _project(client)
    validate = f"/api/projects/{project_id}/content/definitions/validate"
    prompt = ANNOTATION_PROMPT.model_dump(mode="json")

    before_content = client.post(validate, json={"content": prompt}, headers=headers)
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        json={"title": "Add a prompt", "edits": [{"operation": "create", "content": prompt}]},
        headers=headers,
    )
    valid = client.post(validate, json={"content": prompt}, headers=headers)
    step = annotation_step(MISSING_PROMPT_VERSION, MISSING_ITEM).model_dump(mode="json")
    dangling = client.post(validate, json={"content": step}, headers=headers)
    malformed = client.post(
        validate,
        json={"content": {"kind": "step", "definition": {"kind": "agent"}}},
        headers=headers,
    )

    assert before_content.status_code == 200, before_content.text
    # A draft other than a Workflow has no step plans or input fills (WD-1+3 D-6, F102 CP-04).
    assert before_content.json() == {
        "valid": True,
        "problems": [],
        "shapes": None,
        "plans": None,
        "declared_inputs": None,
        "input_fills": None,
    }
    assert proposed.status_code == 201, proposed.text
    assert valid.status_code == 200, valid.text
    assert valid.json() == {
        "valid": True,
        "problems": [],
        "shapes": None,
        "plans": None,
        "declared_inputs": None,
        "input_fills": None,
    }
    assert dangling.status_code == 200, dangling.text
    assert not dangling.json()["valid"]
    assert "content.definition.prompt" in {
        problem["path"] for problem in dangling.json()["problems"]
    }
    assert malformed.status_code == 200
    assert all(problem["path"].startswith("content.") for problem in malformed.json()["problems"])


def test_reuse_search_is_ranked_filtered_and_reads_only_merged_content(client: TestClient) -> None:
    project_id, headers = _project(client)
    url = f"/api/projects/{project_id}/content/process-items/search"
    assert client.get(url, params={"query": "entities"}).status_code == 401
    assert (
        client.get(url, params={"query": "entities", "limit": 0}, headers=headers).status_code
        == 422
    )
    assert (
        client.get(
            url, params={"query": "entities", "kinds": "unknown"}, headers=headers
        ).status_code
        == 422
    )
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        headers=headers,
        json={
            "title": "Reusable prompt",
            "edits": [
                {
                    "operation": "create",
                    "content": ANNOTATION_PROMPT.model_dump(mode="json"),
                }
            ],
        },
    )
    assert proposed.status_code == 201, proposed.text
    before = client.get(url, params={"query": "entities"}, headers=headers)
    assert before.status_code == 200, before.text
    assert before.json()["items"] == []
    body = proposed.json()
    change_set = f"/api/content/change-sets/{body['change_set']['change_set_id']}"
    approved = client.post(
        f"{change_set}/decisions",
        headers=headers,
        json={"kind": "approve", "reviewed_head": body["head"]},
    )
    assert approved.status_code == 200, approved.text
    merged = client.post(
        f"{change_set}/merge",
        headers=headers,
        json={"reviewed_head": body["head"], "reason": "Reuse this fictional prompt."},
    )
    assert merged.status_code == 200, merged.text
    found = client.get(
        url, params={"query": "entities", "kinds": "prompt", "limit": 1}, headers=headers
    )
    assert found.status_code == 200, found.text
    (hit,) = found.json()["items"]
    assert hit["name"] == "Annotate entities"
    assert hit["reference"] == f"{hit['item_id']}@{hit['version']}"
    assert hit["description"] == ""
    assert hit["score"] > 0
    filtered = client.get(url, params={"query": "entities", "kinds": "step"}, headers=headers)
    assert filtered.json()["items"] == []

    duplicate = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        headers=headers,
        json={
            "title": "Duplicate prompt",
            "edits": [
                {
                    "operation": "create",
                    "content": ANNOTATION_PROMPT.model_dump(mode="json"),
                }
            ],
        },
    )
    assert duplicate.status_code == 201, duplicate.text
    duplicate_id = duplicate.json()["change_set"]["change_set_id"]
    review = client.get(f"/api/content/change-sets/{duplicate_id}/review", headers=headers)
    assert review.status_code == 200, review.text
    (finding,) = review.json()["conflict_check"]["findings"]
    assert finding["kind"] == "possible_duplicate"
    assert finding["level"] == "check"
    assert finding["message"] == "identical to Annotate entities"
    assert finding["via"] == hit["reference"]
