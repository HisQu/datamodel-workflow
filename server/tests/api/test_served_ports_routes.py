"""Spec: F102 CP-04: module B serves what the Workflow editor binds and shows: a shipped step
version's read carries its ports, its response's parts included, and the check of a shipped
Workflow that binds the fork point finds no problem and says what fills each input."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.seeding import DmwApiClient
from tests.api.routes.data.test_instance_data_routes import _ok
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def test_b_serves_a_shipped_steps_ports_and_workflows_fills(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    world, library = library_world, seeded_library.library_project_id
    api = DmwApiClient(TestClientTransport(world.client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    # "Review the change" (review_change_set) and "Correct knowledge data" (`@fork_point`).
    step, workflow = (
        _ok(world.client.get(f"/api/content/items/{reference}", headers=world.headers))
        for reference in (
            api.item_reference(library, "01a17d13-e087-7305-8655-076154dd7a86"),
            api.item_reference(library, "01a15ec0-9928-7280-ba3b-cedf2aabee48"),
        )
    )
    check = {"content": workflow["definition"], "item_id": "01a15ec0-9928-7280-ba3b-cedf2aabee48"}
    path = f"/api/projects/{library}/content/definitions/validate"
    checked = _ok(world.client.post(path, json=check, headers=world.headers))
    ports = step["ports"]
    assert isinstance(ports, dict)
    assert ports["outputs"] == {"comment": ["text"], "choice": ["choice"], "result": ["change_set"]}
    assert checked["problems"] == []
    assert checked["input_fills"] == {
        "correct": {"instance_data": "fork_point"},
        "accept": {"result": "step_output"},
    }
    # `accept` moved before `correct`: B says so at the binding, the path the editor marks the
    # moved step's card by (editorProblems.test.ts, AU-6).
    definition = workflow["definition"]
    assert isinstance(definition, dict)
    assert isinstance(definition["steps"], list)
    moved = {**check, "content": {**definition, "steps": definition["steps"][::-1]}}
    assert _ok(world.client.post(path, json=moved, headers=world.headers))["problems"] == [
        {
            "path": "content.workflow.steps.0.input_bindings.result",
            "message": "step 'accept' binds input 'result' to 'correct', "
            "which is not an earlier step",
            "check": None,
            "limit": None,
            "rule": None,
            "values": {},
        }
    ]
