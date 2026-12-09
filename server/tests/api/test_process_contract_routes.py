"""The step listing (F36, ADR-0032 D2; built provisionally, awaiting acceptance): a reader
of a project sees its own steps and those of the library it pins, each with its inputs
and outputs. Fictional projects and people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.api.project_groups import let_sole_curators_merge
from tests.api.test_pinned_library_reads import _bindings, _merged
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.content.versioning.test_change_set_routes import _assert_problem, _project_with_reader
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration


def _human_step(name: str, accepts: list[str]) -> dict[str, JsonValue]:
    return {
        "operation": "create",
        "content": {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": name,
                "description": "A participant checks a fictional draft.",
                "translations": {
                    "de": {
                        "name": "Unseren Entwurf prüfen"
                        if name == "Check our draft"
                        else "Den Bibliotheksentwurf prüfen",
                        "description": "Eine beteiligte Person prüft einen fiktiven Entwurf.",
                    }
                },
                "instructions": "Check the draft and comment on it.",
                "inputs": {"draft": {"accepts": list(accepts), "required": True}},
                "response": {"kind": "text"},
            },
        },
    }


def test_the_step_listing_shows_own_and_pinned_library_steps(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            _list_steps(client)
    finally:
        release_test_database(settings)


def _list_steps(client: TestClient) -> None:
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    let_sole_curators_merge(client, administrator, project_id, "data_model", "governance")
    library_id = client.post(
        "/api/projects", json={"name": "Fictional library"}, headers=administrator
    ).json()["id"]
    _merged(
        client,
        administrator,
        library_id,
        administrator_id,
        [_bindings("library", {}), _human_step("Check the library draft", ["text", "annotations"])],
    )
    library = client.get(f"/api/projects/{library_id}/content", headers=administrator).json()
    pin = _bindings("project", {library_id: library["latest_version"]})
    _merged(
        client,
        administrator,
        project_id,
        administrator_id,
        [pin, _human_step("Check our draft", ["text"])],
    )

    listed = client.get(f"/api/projects/{project_id}/content/steps", headers=reader)

    assert listed.status_code == 200, listed.text
    steps = {str(at(step, "name")): step for step in each(listed.json(), "steps")}
    assert (
        at(steps["Check our draft"], "library"),
        at(steps["Check the library draft"], "library"),
    ) == (None, library_id)
    library_step = steps["Check the library draft"]
    assert at(library_step, "step_kind") == "human"
    assert at(library_step, "inputs") == [
        {
            "name": "draft",
            "accepts": [
                {"type": "http://www.w3.org/2001/XMLSchema#string"},
                {"type": "https://w3id.org/hisqu/dmw/process#Annotation", "many": True},
            ],
            "required": True,
            "default": None,
            "label": "Draft",
            "description": "",
            # No tool parameter: it declares nothing beyond its types (#230).
            "constraints": {},
        }
    ]
    assert at(library_step, "outputs") == [
        {"name": "comment", "produces": [{"type": "http://www.w3.org/2001/XMLSchema#string"}]}
    ]
    filtered = client.get(
        f"/api/projects/{project_id}/content/steps", params={"query": "our"}, headers=reader
    )
    assert [at(step, "name") for step in each(filtered.json(), "steps")] == ["Check our draft"]
    # Spec: RL-2 / P-21: German labels can also be found by their German words.
    german = client.get(
        f"/api/projects/{project_id}/content/steps",
        params={"query": "unseren"},
        headers={**reader, "Accept-Language": "de-AT"},
    )
    assert german.status_code == 200, german.text
    assert "Check our draft" in str(at(each(german.json(), "steps")[0], "search_text"))
    assert [at(step, "name") for step in each(german.json(), "steps")] == ["Unseren Entwurf prüfen"]
    workflows = client.get(f"/api/projects/{project_id}/content/workflows", headers=reader)
    assert workflows.status_code == 200, workflows.text
    assert all(at(entry, "inputs") == [] for entry in each(workflows.json(), "workflows"))

    prepared = client.post(
        f"/api/projects/{project_id}/content/prepare",
        json={
            "available": [{"types": ["https://w3id.org/hisqu/dmw/process#Document"]}],
            "values": {},
        },
        headers=reader,
    )
    assert prepared.status_code == 200, prepared.text
    assert prepared.json()["workflows"] == []
    refused = client.post(
        f"/api/projects/{project_id}/content/prepare",
        json={"available": [{"types": ["page"]}]},
        headers=reader,
    )
    assert refused.status_code == 422, refused.text


def test_the_step_listing_gives_talk_steps_only_when_asked(tmp_path: Path) -> None:
    """Spec: F105 and the brief of 4 Nov for Johannes's 06:59 words, "the same flexibility to add
    an optional review step at any point": a review the step editor makes offers a talk step of
    the project's pinned library. The listing gives it when asked for talk steps, with the exact
    version a review pins, and never among the steps a Workflow places."""
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, administrator_id, reader = _project_with_reader(client)
            let_sole_curators_merge(client, administrator, project_id, "data_model", "governance")
            library_id = client.post(
                "/api/projects", json={"name": "Fictional library"}, headers=administrator
            ).json()["id"]
            made = _merged(
                client,
                administrator,
                library_id,
                administrator_id,
                [_bindings("library", {}), _TALK_PROMPT],
            )
            (prompt,) = [
                str(at(item, "new")) for item in each(made, "items") if at(item, "kind") == "prompt"
            ]
            made = _merged(client, administrator, library_id, administrator_id, [_talk(prompt)])
            (talk,) = [str(at(item, "new")) for item in each(made, "items")]
            library = client.get(
                f"/api/projects/{library_id}/content", headers=administrator
            ).json()
            _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [
                    _bindings("project", {library_id: library["latest_version"]}),
                    _human_step("Check our draft", ["text"]),
                ],
            )
            steps = f"/api/projects/{project_id}/content/steps"

            placed = client.get(steps, headers=reader)
            offered = client.get(steps, params={"kind": "talk"}, headers=reader)

            assert placed.status_code == 200, placed.text
            assert [at(step, "name") for step in each(placed.json(), "steps")] == [
                "Check our draft"
            ]
            assert offered.status_code == 200, offered.text
            assert [
                (at(step, "reference"), at(step, "step_kind"), at(step, "library"))
                for step in each(offered.json(), "steps")
            ] == [(talk, "talk", library_id)]
    finally:
        release_test_database(settings)


_TALK_PROMPT: dict[str, JsonValue] = {
    "operation": "create",
    "content": {
        "kind": "prompt",
        "name": "Talk with the fictional agent",
        "text": "The review changed:\n{changes}\n\nThe request:\n{request}\n",
    },
}


def _talk(prompt: str) -> dict[str, JsonValue]:
    return {
        "operation": "create",
        "content": {
            "kind": "step",
            "definition": {
                "kind": "talk",
                "name": "Talk with the agent",
                "description": "Send the review's changes and a request to the agent.",
                "prompt": prompt,
            },
        },
    }


def _workflow(step: str, description: str, default: JsonValue = None) -> dict[str, JsonValue]:
    """A Workflow of one person step whose required `draft` a run gives (W-7 B): a Workflow
    input fills it, so the Workflow is valid and the step still asks a person for it, unless
    the input has a `default`."""
    return {
        "kind": "workflow",
        "name": "Check a fictional draft",
        "description": description,
        "structure": {"kind": "sequence"},
        "steps": [
            {
                "key": "check",
                "step": step,
                "role": "main",
                "start": "automatic",
                "input_bindings": {},
            }
        ],
        "exports": {},
        "derived_from": None,
        "declared_inputs": [
            {
                "name": "draft",
                "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
                "required": True,
                "default": default,
                "label": "Draft",
                "description": "The fictional draft to check.",
                "destination": "check.draft",
            }
        ],
    }


def test_an_earlier_workflow_version_is_planned_for_its_graph(tmp_path: Path) -> None:
    """WD-1+3, Sol round 1 S1: a Workflow page shows any version the project can read, such as
    the one an artifact names as its maker; its step plans, and so its cards' axes, come with
    it, also after a newer version replaced it in the listing that `prepare` starts from."""
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, administrator_id, reader = _project_with_reader(client)
            made = _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [_human_step("Check our draft", ["text"])],
            )
            (step,) = [str(at(item, "new")) for item in each(made, "items")]
            first = _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [{"operation": "create", "content": _workflow(step, "The first version.")}],
            )
            (earlier,) = [str(at(item, "new")) for item in each(first, "items")]
            _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [
                    {
                        "operation": "replace",
                        "item_id": earlier.split("@")[0],
                        "content": _workflow(step, "The second version."),
                    }
                ],
            )

            # `prepare` starts only Workflows the project lists, which no longer holds this one.
            started = client.post(
                f"/api/projects/{project_id}/content/prepare",
                json={"workflow": earlier},
                headers=reader,
            )
            assert started.status_code == 404, started.text
            planned = client.get(
                f"/api/projects/{project_id}/content/workflows/{earlier}/step-plans", headers=reader
            )

            assert planned.status_code == 200, planned.text
            (check,) = each(planned.json(), "steps")
            assert (at(check, "step_key"), at(check, "needs_person"), at(check, "uses_llm")) == (
                "check",
                True,
                False,
            )
            assert [at(item, "asks_person") for item in each(check, "inputs")] == [True]
    finally:
        release_test_database(settings)


def test_only_reviewed_workflow_versions_the_project_may_name_are_planned(
    tmp_path: Path,
) -> None:
    """WD-1+3, Sol rounds 2 and 3, S2: the plan read plans a reviewed Workflow of the library
    version the project pins, never the library's drafts, which its object store holds too
    (`may_reference`, M-3, JD-2), nor a draft of the project's own, whose pins were never
    reviewed (`is_reviewed`, P-5)."""
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, administrator_id, reader = _project_with_reader(client)
            let_sole_curators_merge(client, administrator, project_id, "data_model", "governance")
            library_id = client.post(
                "/api/projects", json={"name": "Fictional library"}, headers=administrator
            ).json()["id"]
            made = _merged(
                client,
                administrator,
                library_id,
                administrator_id,
                [_bindings("library", {}), _human_step("Check the library draft", ["text"])],
            )
            (step,) = [
                str(at(item, "new")) for item in each(made, "items") if at(item, "kind") == "step"
            ]
            reviewed = _merged(
                client,
                administrator,
                library_id,
                administrator_id,
                [{"operation": "create", "content": _workflow(step, "Reviewed in the library.")}],
            )
            (published,) = [str(at(item, "new")) for item in each(reviewed, "items")]
            library = client.get(
                f"/api/projects/{library_id}/content", headers=administrator
            ).json()
            _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [_bindings("project", {library_id: library["latest_version"]})],
            )
            proposed = client.post(
                f"/api/projects/{library_id}/content/change-sets",
                json={
                    "title": "Fictional draft",
                    "edits": [
                        {"operation": "create", "content": _workflow(step, "A library draft.")}
                    ],
                },
                headers=administrator,
            )
            assert proposed.status_code == 201, proposed.text
            (draft,) = [str(at(item, "new")) for item in each(proposed.json(), "items")]
            own = client.post(
                f"/api/projects/{project_id}/content/change-sets",
                json={
                    "title": "Fictional own draft",
                    "edits": [{"operation": "create", "content": _workflow(step, "An own draft.")}],
                },
                headers=administrator,
            )
            assert own.status_code == 201, own.text
            (own_draft,) = [str(at(item, "new")) for item in each(own.json(), "items")]

            plans = f"/api/projects/{project_id}/content/workflows/{{}}/step-plans"
            assert client.get(plans.format(published), headers=reader).status_code == 200
            _assert_problem(
                client.get(plans.format(draft), headers=reader), 404, "resource_not_found"
            )
            # An own draft's pins were never reviewed (Sol round 3, S2): its plans are the editor's.
            _assert_problem(
                client.get(plans.format(own_draft), headers=reader), 404, "resource_not_found"
            )
    finally:
        release_test_database(settings)


def test_an_unsaved_workflow_draft_is_planned_as_its_saved_version_would_be(
    tmp_path: Path,
) -> None:
    """WD-1+3 D-6 and S4-G1: the editor's draft check returns module B's plans of the
    unsaved draft, and the inputs it stores once one of them has a default, so a Workflow
    default given in the editor shows the input covered before anything is saved. A draft
    whose required input nothing fills is planned too, that input open; a draft of another
    kind has neither: nothing is known."""
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, administrator_id, reader = _project_with_reader(client)
            made = _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [_human_step("Check our draft", ["text"])],
            )
            (step,) = [str(at(item, "new")) for item in each(made, "items")]
            validate = f"/api/projects/{project_id}/content/definitions/validate"

            def checked(draft: dict[str, JsonValue]) -> object:
                answer = client.post(validate, json={"content": draft}, headers=reader)
                assert answer.status_code == 200, answer.text
                return answer.json()

            def asked(draft: dict[str, JsonValue]) -> list[object]:
                (check,) = each(checked(draft), "plans")
                assert (at(check, "step_key"), at(check, "needs_person")) == ("check", True)
                return [at(item, "asks_person") for item in each(check, "inputs")]

            open_draft = _workflow(step, "Not saved.")
            assert asked(open_draft) == [True]
            assert asked(_workflow(step, "Not saved.", default="A fictional draft.")) == [False]

            # Stored inputs derived on read, as the library's Workflows have them: nothing
            # fills `draft`, so the rules refuse the draft, and B still plans it open.
            derived = {key: value for key, value in open_draft.items() if key != "declared_inputs"}
            assert at(checked(derived), "valid") is False
            assert asked(derived) == [True]
            (entry,) = each(checked(derived), "declared_inputs")
            assert isinstance(entry, dict)
            assert (entry["destination"], entry["default"]) == ("check.draft", None)
            # The editor writes B's list with a default: valid, and the input covered.
            with_default: dict[str, JsonValue] = {**entry, "default": "A fictional draft."}
            given: dict[str, JsonValue] = {**derived, "declared_inputs": [with_default]}
            assert at(checked(given), "valid") is True
            assert asked(given) == [False]

            a_step = at(_human_step("Check another draft", ["text"]), "content")
            assert isinstance(a_step, dict)
            stepped = checked(a_step)
            assert (at(stepped, "plans"), at(stepped, "declared_inputs")) == (None, None)
    finally:
        release_test_database(settings)
