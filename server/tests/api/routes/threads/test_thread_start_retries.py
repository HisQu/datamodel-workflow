"""Spec: a Thread start is idempotent by the client's key (threads.md T-3; BA15D-01). A start
retried with the same request, after the project's model version moved on, returns the Thread
the first made, unchanged: what entry 1 records comes from the request, not from the moment
it is sent. Another request under the same key is refused. Fictional people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.threads_setup import SERVER_ORIGIN, ApiWorld, build_api_world
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import at, facts_of, workflow_of

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


pytestmark = pytest.mark.mongo_integration


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


def _move_the_model_on(world: ApiWorld) -> None:
    """A merged change: the project's latest model version is a newer one."""
    proposed = world.client.post(
        f"/api/projects/{world.project_id}/content/change-sets",
        json={
            "title": "A fictional later change",
            "edits": [
                {
                    "operation": "create",
                    "content": {
                        "kind": "prompt",
                        "name": "A later fictional prompt",
                        "text": "Name the fictional places again.",
                    },
                }
            ],
        },
        headers=world.headers,
    )
    assert proposed.status_code == 201, proposed.text
    merged = world.client.post(
        f"/api/content/change-sets/{proposed.json()['change_set']['change_set_id']}/merge",
        json={"reviewed_head": proposed.json()["head"], "reason": "Fictional."},
        headers=world.headers,
    )
    assert merged.status_code == 200, merged.text


def test_a_retried_start_returns_its_thread_after_the_model_moved_on(
    api_world: ApiWorld,
) -> None:
    world = api_world
    request: dict[str, object] = {
        "title": "A retried fictional start",
        "workflow": workflow_of(world.thread_body),
        "bindings": facts_of(world.thread_body)["bindings"],
        "settings": facts_of(world.thread_body)["settings"],
        "client_request_id": "start-retried",
    }
    starts = f"/api/projects/{world.project_id}/threads"
    first = world.client.post(starts, headers=world.headers, json=request)
    assert first.status_code == 201, first.text
    _move_the_model_on(world)

    again = world.client.post(starts, headers=world.headers, json=request)

    assert again.status_code == 201, again.text
    assert again.json()["thread_id"] == first.json()["thread_id"], "the Thread the first made"
    assert at(again.json(), "facts", "bindings") == at(first.json(), "facts", "bindings")
    listed = world.client.get(starts, headers=world.headers).json()
    assert [t["title"] for t in listed].count("A retried fictional start") == 1
    other = world.client.post(
        starts, headers=world.headers, json={**request, "title": "Another fictional start"}
    )
    assert other.status_code == 409, other.text
    assert other.json()["code"] == "idempotency_key_conflict"
