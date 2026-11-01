"""Spec: F102 CP-04: module B serves what the Workflow editor binds and shows. A shipped step
version's read carries its ports, its response's output parts included, and the definition
check of a shipped Workflow that binds the fork point finds no problem and says the fork
point fills that input. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.seeding import DmwApiClient
from tests.api.routes.data.test_instance_data_routes import _ok
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

REVIEW_THE_CHANGE: Final = "01a17d13-e087-7305-8655-076154dd7a86"
CORRECT_KNOWLEDGE_DATA: Final = "01a15ec0-9928-7280-ba3b-cedf2aabee48"


def test_b_serves_a_shipped_steps_ports_and_a_shipped_workflows_fills(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    world = library_world
    library = seeded_library.library_project_id
    api = DmwApiClient(TestClientTransport(world.client))
    api.log_in(CURATOR_EMAIL, PASSWORD)

    def read(item_id: str) -> dict[str, JsonValue]:
        reference = api.item_reference(library, item_id)
        return _ok(world.client.get(f"/api/content/items/{reference}", headers=world.headers))

    ports = read(REVIEW_THE_CHANGE)["ports"]
    assert isinstance(ports, dict)
    assert ports["outputs"] == {"comment": ["text"], "choice": ["choice"], "result": ["change_set"]}
    checked = _ok(
        world.client.post(
            f"/api/projects/{library}/content/definitions/validate",
            json={
                "content": read(CORRECT_KNOWLEDGE_DATA)["definition"],
                "item_id": CORRECT_KNOWLEDGE_DATA,
            },
            headers=world.headers,
        )
    )
    assert checked["problems"] == []
    fills = checked["input_fills"]
    assert isinstance(fills, dict)
    assert fills["correct"] == {"instance_data": "fork_point"}
    assert fills["accept"] == {"result": "step_output"}
