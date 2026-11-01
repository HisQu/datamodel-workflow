"""Label-list form payloads, checked and saved in disposable fictional projects."""

from copy import deepcopy

import pytest
from fastapi.testclient import TestClient
from pydantic import JsonValue

from tests.api.routes.process_authoring.test_process_authoring_routes import _project
from tests.api.routes.process_authoring.test_process_authoring_routes import client as client  # noqa: PLC0414 - pytest fixture

pytestmark = pytest.mark.mongo_integration

LABELS: dict[str, JsonValue] = {
    "kind": "label_list",
    "name": "Fictional letters",
    "description": "Labels for a fictional corpus.",
    "labels": [
        {
            "key": "person",
            "name": "Person",
            "description": "A named individual.",
            "guidelines": "Mark **names** only.\nLeave titles out.",
            "examples": ["Ada\nFictional", "Bo Fictional"],
            "ontology_terms": ["urn:fictional:Person", "https://example.invalid/Actor"],
        },
        {
            "key": "place",
            "name": "Place",
            "description": "",
            "guidelines": "",
            "examples": [],
            "ontology_terms": [],
        },
    ],
}


def test_a_first_label_list_validates_without_creating_project_content(client: TestClient) -> None:
    project, headers = _project(client)
    validated = client.post(
        f"/api/projects/{project}/content/definitions/validate",
        json={"content": LABELS},
        headers=headers,
    )
    assert validated.status_code == 200, validated.text
    assert validated.json() == {
        "valid": True,
        "problems": [],
        "shapes": None,
        "plans": None,
        "declared_inputs": None,
        "input_fills": None,
    }
    assert client.get(f"/api/projects/{project}/content", headers=headers).status_code == 404


@pytest.mark.parametrize(
    ("field", "value", "path"),
    [
        ("name", "", "name"),
        ("labels", [], "labels"),
        ("key", "Invalid key", "labels.0.key"),
        ("ontology_terms", ["not an IRI"], "labels.0.ontology_terms.0"),
        ("examples", [""], "labels.0.examples.0"),
    ],
)
def test_invalid_form_fields_get_server_problem_paths(
    client: TestClient, field: str, value: JsonValue, path: str
) -> None:
    project, headers = _project(client)
    content = deepcopy(LABELS)
    if field in {"name", "labels"}:
        content[field] = value
    else:
        labels = content["labels"]
        assert isinstance(labels, list)
        label = labels[0]
        assert isinstance(label, dict)
        label[field] = value
    response = client.post(
        f"/api/projects/{project}/content/definitions/validate",
        json={"content": content},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert not response.json()["valid"]
    assert any(problem["path"].endswith(path) for problem in response.json()["problems"])


def test_a_failed_field_check_is_named_with_its_bound_for_the_readers_language(
    client: TestClient,
) -> None:
    """Spec: TB2-02, PK-4+5 D-4: a form says a field's problem in the reader's language from
    the check that failed and its bound, never pydantic's English; an empty required field is
    missing, never checked against its pattern (the 1a taste round, T1)."""
    project, headers = _project(client)
    content = {**deepcopy(LABELS), "name": "", "labels": []}
    response = client.post(
        f"/api/projects/{project}/content/definitions/validate",
        json={"content": content},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    checks = {
        problem["path"].rpartition(".")[2]: (problem["check"], problem["limit"])
        for problem in response.json()["problems"]
    }
    assert checks["name"] == ("missing", None)
    assert checks["labels"] == ("too_short", 1)


def test_duplicate_label_keys_are_rejected(client: TestClient) -> None:
    project, headers = _project(client)
    content = deepcopy(LABELS)
    labels = content["labels"]
    assert isinstance(labels, list)
    label = labels[1]
    assert isinstance(label, dict)
    label["key"] = "person"
    response = client.post(
        f"/api/projects/{project}/content/definitions/validate",
        json={"content": content},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert not response.json()["valid"]
    # The label list's own rule keeps its sentence, without pydantic's prefix, and names no check.
    problem = response.json()["problems"][0]
    assert problem["message"].startswith("label keys must be unique")
    assert problem["check"] is None


def test_label_list_create_read_edit_round_trip(client: TestClient) -> None:
    project, headers = _project(client)
    proposed = client.post(
        f"/api/projects/{project}/content/change-sets",
        json={
            "title": "Create fictional labels",
            "edits": [{"operation": "create", "content": LABELS}],
        },
        headers=headers,
    )
    assert proposed.status_code == 201, proposed.text
    view = proposed.json()
    reference = view["items"][0]["new"]
    read = client.get(f"/api/content/items/{reference}", headers=headers)
    assert read.status_code == 200, read.text
    assert read.json()["definition"] == LABELS
    edited = read.json()["definition"]
    edited["name"] = "Revised fictional labels"
    edited["labels"].reverse()
    edited["labels"][1]["guidelines"] += "\nInclude signatures."
    changed = client.post(
        f"/api/content/change-sets/{view['change_set']['change_set_id']}/commits",
        json={
            "expected_head": view["head"],
            "edits": [
                {
                    "operation": "replace",
                    "item_id": reference.split("@")[0],
                    "based_on": reference.split("@")[1],
                    "content": edited,
                }
            ],
        },
        headers=headers,
    )
    assert changed.status_code == 200, changed.text
    new_reference = changed.json()["items"][0]["new"]
    assert (
        client.get(f"/api/content/items/{new_reference}", headers=headers).json()["definition"]
        == edited
    )
    # Saving leaves the proposal for review; main still has no labels.
    main = client.get(f"/api/projects/{project}/content/items", headers=headers)
    assert main.status_code == 200, main.text
    assert main.json()["items"] == []
