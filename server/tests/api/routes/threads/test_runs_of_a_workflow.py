"""Spec: the Runs of a Workflow (#192): the project's Runs list, filtered to those that follow
one Workflow now, and how many they are, whatever the page's limit and the project's other
Runs. Fictional people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.threads_setup import SERVER_ORIGIN, ApiWorld, build_api_world
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import facts_of, workflow_of

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue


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


def _start(world: ApiWorld, key: str, workflow: str | None) -> str:
    started = world.client.post(
        f"/api/projects/{world.project_id}/threads",
        headers=world.headers,
        json={
            "title": f"Fictional Run {key}",
            "workflow": workflow,
            "bindings": facts_of(world.thread_body)["bindings"],
            "settings": facts_of(world.thread_body)["settings"],
            "client_request_id": key,
        },
    )
    assert started.status_code == 201, started.text
    return str(started.json()["thread_id"])


def test_the_runs_list_and_count_of_one_workflow(api_world: ApiWorld) -> None:
    world = api_world
    workflow = workflow_of(world.thread_body)
    assert workflow is not None
    item = workflow.split("@", 1)[0]
    following = {str(world.thread_id), _start(world, "second", workflow)}
    free = _start(world, "free", None)
    threads = f"/api/projects/{world.project_id}/threads"

    def listed(params: dict[str, str | int]) -> list[JsonValue]:
        response = world.client.get(threads, headers=world.headers, params=params)
        assert response.status_code == 200, response.text
        body: list[JsonValue] = response.json()
        return body

    everything = {str(run["thread_id"]) for run in listed({}) if isinstance(run, dict)}
    assert everything >= {*following, free}
    filtered = {
        str(run["thread_id"]) for run in listed({"workflow": item}) if isinstance(run, dict)
    }
    assert filtered == following, "only the Runs that follow the Workflow"
    # A page of one still counts both: the count is not the page's length.
    assert len(listed({"workflow": item, "limit": 1})) == 1
    counted = world.client.get(f"{threads}/count", headers=world.headers, params={"workflow": item})
    assert counted.status_code == 200, counted.text
    assert counted.json() == {"count": 2}
