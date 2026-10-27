"""Memories over HTTP (memory.md MEM-7): keeping a passage, the catalogue each person sees,
retiring, restoring and deleting, the agent memory policy and **Run cleanup now**, with
who may do what. Fictional people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY
from dmw.api.threads_ports import AccountsMemoryPermissions
from dmw.kernel.ids import ProjectId, UserId
from tests.api.routes.data.knowledge_world import member as _member
from tests.api.threads_setup import SERVER_ORIGIN, ApiWorld, build_api_world
from tests.content.mongo_support import (
    THREADS_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from httpx2 import Response
    from pydantic import JsonValue

    from dmw.api.resources import ApplicationResources

pytestmark = pytest.mark.mongo_integration

PASSAGE = "Dates before 1582 follow the Julian calendar in this fictional register."
QUOTE = "follow the Julian calendar"


async def _administers(
    permission: AccountsMemoryPermissions, project: ProjectId, user: UserId
) -> bool:
    """What the memory cleanup asks of module A: `manage_members`, now."""
    return (await permission.rights(project, user)).administer


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        database_prefix=THREADS_TEST_DATABASE_PREFIX,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        drop_test_database(settings)


def _ok(response: Response, status: int = 200) -> dict[str, JsonValue]:
    assert response.status_code == status, response.text
    body: dict[str, JsonValue] = response.json()
    return body


def _entry(world: ApiWorld) -> str:
    posted = _ok(
        world.client.post(
            f"/api/threads/{world.thread_id}/messages",
            json={"text": PASSAGE, "client_message_id": "julian-dates"},
            headers=world.headers,
        ),
        201,
    )
    return f"{world.thread_id}#{posted['number']}"


def _keep(world: ApiWorld, headers: dict[str, str], entry: str, scope: str, title: str) -> Response:
    return world.client.post(
        f"/api/projects/{world.project_id}/memories",
        headers=headers,
        json={
            "scope": scope,
            "title": title,
            "note": "Convert to Gregorian only on export.",
            "sources": [{"entry": entry, "quote": QUOTE}],
        },
    )


def _catalogue(world: ApiWorld, headers: dict[str, str], query: str = "") -> list[object]:
    response = world.client.get(
        f"/api/projects/{world.project_id}/memories{query}", headers=headers
    )
    assert response.status_code == 200, response.text
    body: list[object] = response.json()
    return body


def test_each_person_sees_project_memories_and_only_their_own_personal_ones(
    api_world: ApiWorld,
) -> None:
    world = api_world
    entry = _entry(world)
    shared = _ok(_keep(world, world.headers, entry, "project", "Julian dates"), 201)
    mine = _ok(_keep(world, world.headers, entry, "personal", "My reminder"), 201)
    assert at(shared, "sources", 0, "text") == QUOTE
    assert (at(shared, "state"), at(shared, "origin", "kind")) == ("active", "person")
    assert {at(memory, "title") for memory in _catalogue(world, world.headers)} == {
        "Julian dates",
        "My reminder",
    }

    reader, _ = _member(
        world, "bo.reader@example.invalid", {"project_id": world.project_id, "role": "reader"}
    )
    (seen,) = _catalogue(world, reader)
    assert (at(seen, "title"), at(seen, "may_change")) == ("Julian dates", False)
    # One memory by ID, under the catalogue's rule: a personal one only for its owner.
    memories_path = f"/api/projects/{world.project_id}/memories"
    one = _ok(world.client.get(f"{memories_path}/{shared['memory_id']}", headers=reader))
    assert at(one, "title") == "Julian dates"
    assert (
        world.client.get(f"{memories_path}/{mine['memory_id']}", headers=reader).status_code == 404
    )
    # Every member may keep (`memory_keep_roles`). A reader may not approve, so under the
    # default `confirm` their project memory waits for review (ADR-0031 D5).
    waiting = _ok(_keep(world, reader, entry, "project", "A reader's project memory"), 201)
    assert (at(waiting, "state"), at(waiting, "may_confirm")) == ("proposed", False)
    _ok(_keep(world, reader, entry, "personal", "A reader's own reminder"), 201)
    assert len(_catalogue(world, reader)) == 3
    assert len(_catalogue(world, world.headers)) == 3, "the reader's personal memory is theirs"

    path = f"/api/projects/{world.project_id}/memories/{shared['memory_id']}"
    deleting = world.client.delete(path, headers=reader)
    assert (deleting.status_code, deleting.json()["code"]) == (403, "permission_denied")
    retiring = world.client.post(f"{path}/retire", headers=reader)
    assert retiring.status_code == 403
    outsider, _ = _member(world, "cy.outsider@example.invalid", None)
    hidden = world.client.get(f"/api/projects/{world.project_id}/memories", headers=outsider)
    assert hidden.status_code == 403


def test_the_owner_retires_restores_and_deletes_a_memory(api_world: ApiWorld) -> None:
    world = api_world
    kept = _ok(_keep(world, world.headers, _entry(world), "project", "Julian dates"), 201)
    path = f"/api/projects/{world.project_id}/memories/{kept['memory_id']}"
    retired = _ok(world.client.post(f"{path}/retire", headers=world.headers))
    assert at(retired, "state") == "retired"
    assert _catalogue(world, world.headers) == [], "the default view hides retired memories"
    assert len(_catalogue(world, world.headers, "?state=retired")) == 1
    _ok(world.client.post(f"{path}/restore", headers=world.headers))
    again = world.client.post(f"{path}/restore", headers=world.headers)
    assert (again.status_code, again.json()["code"]) == (409, "illegal_state_transition")
    assert world.client.delete(path, headers=world.headers).status_code == 204
    assert world.client.post(f"{path}/retire", headers=world.headers).status_code == 404


def test_administrators_set_the_agent_memory_policy_and_run_the_cleanup(
    api_world: ApiWorld,
) -> None:
    world = api_world
    policy_path = f"/api/projects/{world.project_id}/memory-policy"
    default = _ok(world.client.get(policy_path, headers=world.headers))
    # Project memories only: personal ones follow each person's own setting (ADR-0031 D5).
    assert default == {"project": "confirm", "may_change": True}
    changed = _ok(world.client.put(policy_path, headers=world.headers, json={"project": "off"}))
    assert changed["project"] == "off"
    old_shape = world.client.put(
        policy_path, headers=world.headers, json={"personal": "confirm", "project": "off"}
    )
    assert old_shape.status_code == 422

    reader, _ = _member(
        world, "bo.reader@example.invalid", {"project_id": world.project_id, "role": "reader"}
    )
    assert at(_ok(world.client.get(policy_path, headers=reader)), "may_change") is False
    refused = world.client.put(policy_path, headers=reader, json={"project": "keep"})
    assert refused.status_code == 403
    cleanup_path = f"/api/projects/{world.project_id}/memories/cleanup"
    assert world.client.post(cleanup_path, headers=reader).status_code == 403
    report = _ok(world.client.post(cleanup_path, headers=world.headers))
    assert report == {"flagged": 0, "retired": 0, "expired": 0, "purged": 0}
    assert each(_catalogue(world, world.headers)) == []


@pytest.mark.parametrize("role", ["reader", "contributor", "project_administrator", None])
def test_cleanup_tools_use_the_catalogues_current_permission_rule(
    api_world: ApiWorld, role: str | None
) -> None:
    world = api_world
    headers, user_id = _member(
        world,
        "bo.cleanup@example.invalid",
        {"project_id": world.project_id, "role": role} if role is not None else None,
    )
    resources = cast(
        "ApplicationResources", world.client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    )
    permission = AccountsMemoryPermissions(resources.accounts)
    assert world.client.portal is not None
    allowed = world.client.portal.call(
        _administers, permission, ProjectId.parse(world.project_id), UserId.parse(user_id)
    )
    response = world.client.post(
        f"/api/projects/{world.project_id}/memories/cleanup", headers=headers
    )
    assert allowed == (response.status_code == 200) == (role == "project_administrator")
    rights = world.client.portal.call(
        permission.rights, ProjectId.parse(world.project_id), UserId.parse(user_id)
    )
    # The shipped memory rules (ADR-0031 D5): every member keeps, contributors and
    # administrators approve, administrators edit any project memory.
    assert (rights.keep, rights.approve, rights.edit) == {
        "reader": (True, False, False),
        "contributor": (True, True, False),
        "project_administrator": (True, True, True),
        None: (False, False, False),
    }[role]
    assert not world.client.portal.call(
        _administers, permission, ProjectId.generate(), UserId.parse(user_id)
    ), "administration of another project grants no rights here"
    assert not world.client.portal.call(
        _administers, permission, ProjectId.parse(world.project_id), UserId.generate()
    ), "missing accounts cannot run cleanup"
    if role == "project_administrator":
        _ok(
            world.client.put(
                f"/api/projects/{world.project_id}/members/{user_id}",
                headers=world.headers,
                json={"role": "contributor"},
            )
        )
        assert not world.client.portal.call(
            _administers, permission, ProjectId.parse(world.project_id), UserId.parse(user_id)
        ), "a permission granted earlier does not survive demotion"
