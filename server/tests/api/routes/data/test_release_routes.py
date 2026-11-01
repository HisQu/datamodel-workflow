"""Releases and the ResearchSpace setting over HTTP (knowledge-data.md K-12, K-13): the
first release creates the project's dataset, the release list names it; who may release is
a project rule (F17); publishing is a
project rule of module A that module D reads, and an installation without a ResearchSpace
says so.
The publication itself is tested with fake adapters (tests/data/knowledge). Fictional data
only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import SystemGroup
from tests.api.project_groups import project_group_id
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

    # ADR-0026's key: the same request again is the same release, not a second one.
    again = ok(
        client.post(
            releases,
            headers=world.headers,
            json={"metadata": METADATA, "members": [source], "expected_latest_version": 0},
        ),
        201,
    )
    assert (again["dataset_id"], at(again, "version", "number")) == (released["dataset_id"], 1)
    stale = client.post(
        releases,
        headers=world.headers,
        json={"metadata": METADATA, "members": [source], "expected_latest_version": 3},
    )
    assert stale.json()["code"] == "dataset_version_conflict"


def test_publishing_is_a_project_rule_module_d_reads(api_world: ApiWorld) -> None:
    """F5 (owner decision, 26 Oct): module A records `publish_to_researchspace` with a reason,
    gated by `manage_project_settings`; module D reads it. Without a ResearchSpace the
    installation says so."""
    world = api_world
    client = world.client
    researchspace = f"/api/projects/{world.project_id}/knowledge-data/researchspace"
    settings = f"/api/projects/{world.project_id}/settings"
    contributor, _ = member(
        world,
        "cy.contributor@example.invalid",
        {"project_id": world.project_id, "role": "contributor"},
    )
    read = ok(client.get(researchspace, headers=contributor))
    assert (read["available"], read["publishes"], read["live"]) == (False, False, None)
    rules = at(ok(client.get(settings, headers=world.headers)), "rules")
    assert isinstance(rules, dict)
    assert rules["publish_to_researchspace"] is False
    change = {"rules": {**rules, "publish_to_researchspace": True}, "reason": "Fictional demo."}
    denied = client.put(settings, headers=contributor, json=change)
    assert denied.json()["code"] == "permission_denied"
    ok(client.put(settings, headers=world.headers, json=change))
    assert ok(client.get(researchspace, headers=contributor))["publishes"] is True
    status = ok(client.get("/api/knowledge-data/researchspace", headers=contributor))
    assert (status["available"], status["status"]) == (False, None)


def test_only_groups_that_hold_releases_make_them(api_world: ApiWorld) -> None:
    """F17 (built provisionally) as permissions revision 3 has it (GS-5): by default only the
    project's Administrators hold Releases; switched on for Contributors, they release too."""
    world = api_world
    client = world.client
    source, _, _ = curated(world)
    contributor, _ = member(
        world,
        "cy.releaser@example.invalid",
        {"project_id": world.project_id, "role": "contributor"},
    )
    releases = f"/api/projects/{world.project_id}/releases"
    request = {"metadata": METADATA, "members": [source], "expected_latest_version": 0}
    refused = client.post(releases, headers=contributor, json=request)
    assert refused.json()["code"] == "permission_denied"
    assert refused.json()["details"]["action"] == "make_release"

    contributors = project_group_id(
        client, world.headers, world.project_id, SystemGroup.CONTRIBUTORS
    )
    given = client.put(
        f"/api/accounts/groups/{contributors}/grants",
        headers=world.headers,
        json={
            "grants": [{"permission": p} for p in ("view", "propose", "release")],
            "reason": None,
        },
    )
    assert given.status_code == 204, given.text
    released = ok(client.post(releases, headers=contributor, json=request), 201)
    assert at(released, "version", "number") == 1
