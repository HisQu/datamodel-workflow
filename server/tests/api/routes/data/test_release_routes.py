"""Releases and the ResearchSpace setting over HTTP (knowledge-data.md K-12, K-13): the
first release creates the project's dataset, the release list names it; only a project
administrator may switch publishing, and an installation without a ResearchSpace says so.
The publication itself is tested with fake adapters (tests/data/knowledge). Fictional data
only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.routes.data.knowledge_world import curated, member, ok
from tests.support import at, each

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

METADATA = {"title": "Fictional register people", "licence": "CC-BY-4.0"}


def test_the_first_release_creates_the_dataset_and_is_listed(api_world: ApiWorld) -> None:
    world = api_world
    client = world.client
    source, _, reader = curated(world)
    releases = f"/api/projects/{world.project_id}/releases"
    assert ok(client.get(releases, headers=reader))["items"] == []
    refused = client.post(
        releases,
        headers=reader,
        json={"metadata": METADATA, "members": [source], "expected_latest_version": 0},
    )
    assert refused.json()["code"] == "permission_denied"
    released = ok(
        client.post(
            releases,
            headers=world.headers,
            json={"metadata": METADATA, "members": [source], "expected_latest_version": 0},
        ),
        201,
    )
    assert at(released, "version", "number") == 1
    assert at(released, "version", "checks_status") == "pass"
    listed = ok(client.get(releases, headers=reader))
    assert [
        (at(item, "title"), at(item, "version", "number")) for item in each(listed, "items")
    ] == [("Fictional register people", 1)]
    assert at(listed, "items", 0, "researchspace") is None
    assert at(listed, "items", 0, "live_in_researchspace") is False
    datasets = ok(client.get(f"/api/projects/{world.project_id}/datasets", headers=reader))
    assert [at(item, "dataset_id") for item in each(datasets, "items")] == [released["dataset_id"]]

    again = client.post(
        releases,
        headers=world.headers,
        json={"metadata": METADATA, "members": [source], "expected_latest_version": 0},
    )
    assert again.json()["code"] == "dataset_version_conflict"


def test_only_project_administrators_switch_publishing(api_world: ApiWorld) -> None:
    world = api_world
    client = world.client
    setting = f"/api/projects/{world.project_id}/knowledge-data/researchspace"
    contributor, _ = member(
        world,
        "cy.contributor@example.invalid",
        {"project_id": world.project_id, "role": "contributor"},
    )
    read = ok(client.get(setting, headers=contributor))
    assert (read["available"], read["publishes"], read["live"]) == (False, False, None)
    denied = client.put(setting, headers=contributor, json={"publishes": True})
    assert denied.json()["code"] == "permission_denied"
    absent = client.put(setting, headers=world.headers, json={"publishes": True})
    assert (absent.status_code, absent.json()["code"]) == (409, "researchspace_not_configured")
    status = ok(client.get("/api/knowledge-data/researchspace", headers=contributor))
    assert (status["available"], status["status"]) == (False, None)
