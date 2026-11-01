"""Memories over HTTP (memory.md MEM-7): keeping a passage, the catalogue each person sees,
retiring, restoring and deleting, and **Run cleanup now**, with who may do what. Every
memory is its owner's alone (J-01 (a)). Fictional people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY
from dmw.api.threads_ports import AccountsMemoryPermissions
from dmw.kernel.ids import ProjectId, UserId
from dmw.threads.memories import MEMORY_REPLY_TOOLS
from tests.api.project_groups import join_project_group, leave_project_group
from tests.api.routes.data.knowledge_world import member as _member
from tests.api.routes.threads.test_threads_routes import (
    _problem_code,
    _rpc,
    _started_turn,
    _tool,
)
from tests.api.threads_setup import (
    SERVER_ORIGIN,
    ApiWorld,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.support import at, each, facts_of
from tests.threads.fictional_threads import finished_payload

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
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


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


def _keep(world: ApiWorld, headers: dict[str, str], entry: str, title: str) -> Response:
    return world.client.post(
        f"/api/projects/{world.project_id}/memories",
        headers=headers,
        json={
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


@pytest.mark.parametrize("policy", ["keep", "confirm", "off"])
def test_cached_session_discovery_supports_later_saving_and_turn_permissions(
    api_world: ApiWorld, policy: str
) -> None:
    """Spec: D-4 / PK-10 S1: one tools/list must support OFF -> KEEP/CONFIRM in-session;
    OFF still withholds saving from the turn and refuses a call."""
    world = api_world
    settings = facts_of(world.thread_body)["settings"]
    assert isinstance(settings, dict)
    world.thread_body = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/threads",
            headers=world.headers,
            json={
                "title": "Fictional memory conversation",
                "workflow": None,
                "bindings": facts_of(world.thread_body)["bindings"],
                "settings": {
                    **settings,
                    "reply_tools": {
                        "dmw": list(MEMORY_REPLY_TOOLS),
                        "skill_servers": [],
                        "agent_skills": [],
                    },
                },
                "client_request_id": "memory-session",
            },
        ),
        201,
    )
    source = _entry(world)
    with connected_connector(world) as connector:
        first = _started_turn(world, connector)
        token = str(at(first, "mcp", "token"))
        accept_turn(connector, first)
        assert "save_memory" not in each(first, "tools", "dmw")
        initialized = _rpc(world, token, "initialize", {"protocolVersion": "2025-11-25"})
        assert at(initialized, "result", "capabilities", "tools", "listChanged") is False
        # A shared agent caches this catalogue while saving is OFF; no second list call.
        cached = {
            at(tool, "name") for tool in each(_rpc(world, token, "tools/list"), "result", "tools")
        }
        assert "save_memory" in cached
        connector.send_text(message("turn.finished", finished_payload(str(at(first, "turn_id")))))
        receive_until(connector, "turn.finished.ack")
        changed = _ok(
            world.client.patch(
                "/api/accounts/users/me/preferences",
                headers=world.headers,
                json={"personal_memory_policy": policy},
            )
        )
        assert changed["personal_memory_policy"] == policy
        _ok(
            world.client.post(
                f"/api/threads/{world.thread_id}/messages",
                headers=world.headers,
                json={
                    "text": "Remember the fictional calendar.",
                    "client_message_id": "after-policy",
                },
            ),
            201,
        )
        second = receive_until(connector, "turn.start")["payload"]
        assert at(second, "agent_session", "key") == at(first, "agent_session", "key")
        allowed = each(second, "tools", "dmw")
        assert ("save_memory" in cached.intersection(allowed)) is (policy != "off")
        assert isinstance(second, dict)
        accept_turn(connector, second)
        # A continued session carries no new MCP access: its agent calls with the session's token.
        assert at(second, "mcp") is None
        saved = _tool(
            world,
            token,
            "save_memory",
            {
                "title": "Fictional calendar",
                "reason": "Use the correct calendar in later turns.",
                "sources": [{"entry": source, "quote": QUOTE}],
            },
        )
        if policy == "off":
            assert _problem_code(saved) == "tool_not_allowed"
        else:
            assert saved["isError"] is False, saved
            assert at(saved, "structuredContent", "state") == (
                "active" if policy == "keep" else "proposed"
            )


def test_each_person_sees_and_changes_only_their_own_memories(api_world: ApiWorld) -> None:
    world = api_world
    entry = _entry(world)
    mine = _ok(_keep(world, world.headers, entry, "Julian dates"), 201)
    assert at(mine, "sources", 0, "text") == QUOTE
    assert (at(mine, "state"), at(mine, "origin", "kind")) == ("active", "person")
    assert (at(mine, "may_change"), at(mine, "may_confirm")) == (True, False)
    assert "scope" not in mine
    assert [at(memory, "title") for memory in _catalogue(world, world.headers)] == ["Julian dates"]
    old_shape = world.client.post(
        f"/api/projects/{world.project_id}/memories",
        headers=world.headers,
        json={"scope": "project", "title": "Shared", "sources": [{"entry": entry, "quote": QUOTE}]},
    )
    assert old_shape.status_code == 422

    reader, _ = _member(
        world, "bo.reader@example.invalid", {"project_id": world.project_id, "role": "reader"}
    )
    assert _catalogue(world, reader) == []
    # A reader keeps their own, active at once: no project rule or review decides it.
    theirs = _ok(_keep(world, reader, entry, "A reader's reminder"), 201)
    assert at(theirs, "state") == "active"
    assert [at(memory, "title") for memory in _catalogue(world, reader)] == ["A reader's reminder"]
    assert len(_catalogue(world, world.headers)) == 1, "the reader's memory is theirs"

    path = f"/api/projects/{world.project_id}/memories/{mine['memory_id']}"
    for attempt in (
        world.client.get(path, headers=reader),
        world.client.patch(path, headers=reader, json={"title": "Taken over"}),
        world.client.post(f"{path}/retire", headers=reader),
        world.client.delete(path, headers=reader),
    ):
        assert (attempt.status_code, attempt.json()["code"]) == (404, "resource_not_found")
    outsider, _ = _member(world, "cy.outsider@example.invalid", None)
    hidden = world.client.get(f"/api/projects/{world.project_id}/memories", headers=outsider)
    assert hidden.status_code == 403


def test_the_owner_retires_restores_and_deletes_a_memory(api_world: ApiWorld) -> None:
    world = api_world
    kept = _ok(_keep(world, world.headers, _entry(world), "Julian dates"), 201)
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


def test_administrators_run_the_cleanup_and_no_project_policy_is_left(
    api_world: ApiWorld,
) -> None:
    world = api_world
    policy_path = f"/api/projects/{world.project_id}/memory-policy"
    assert world.client.get(policy_path, headers=world.headers).status_code == 404
    reader, _ = _member(
        world, "bo.reader@example.invalid", {"project_id": world.project_id, "role": "reader"}
    )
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
    # Every member keeps their own memories; nobody else is asked (J-01 (a)).
    assert rights.read is (role is not None)
    assert not world.client.portal.call(
        _administers, permission, ProjectId.generate(), UserId.parse(user_id)
    ), "administration of another project grants no rights here"
    assert not world.client.portal.call(
        _administers, permission, ProjectId.parse(world.project_id), UserId.generate()
    ), "missing accounts cannot run cleanup"
    if role == "project_administrator":
        # From the project's Administrators into its Contributors.
        join_project_group(
            world.client, world.headers, world.project_id, SystemGroup.CONTRIBUTORS, user_id
        )
        leave_project_group(
            world.client,
            world.headers,
            world.project_id,
            SystemGroup.PROJECT_ADMINISTRATORS,
            user_id,
        )
        assert not world.client.portal.call(
            _administers, permission, ProjectId.parse(world.project_id), UserId.parse(user_id)
        ), "a permission granted earlier does not survive demotion"
