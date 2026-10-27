"""The routes that close the web app's Thread and connector gaps (Q-57, Q-60 to Q-65):
incoming host offers respect project permissions, the Thread list carries each status,
the Thread names its agent mention, the connector address is readable, connectors report
when they were last seen, and a project can be followed on the browser socket.
Fictional people, devices and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.kernel.ids import ProjectId
from tests.api.account_signup import verify_and_approve
from tests.api.threads_setup import (
    PASSWORD,
    SERVER_ORIGIN,
    ApiWorld,
    build_api_world,
    connected_connector,
    receive_until,
)
from tests.content.mongo_support import (
    THREAD_GAPS_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

RECIPIENT_EMAIL: Final = "bea.fictional@example.invalid"


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        database_prefix=THREAD_GAPS_TEST_DATABASE_PREFIX,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        drop_test_database(settings)


def _ok(
    world: ApiWorld,
    method: str,
    path: str,
    headers: dict[str, str],
    *,
    json: dict[str, JsonValue] | None = None,
) -> JsonValue:
    response = world.client.request(method, path, headers=headers, json=json)
    assert response.is_success, response.text
    body: JsonValue = response.json() if response.content else None
    return body


def _recipient(world: ApiWorld) -> tuple[str, dict[str, str]]:
    """A contributor of the project, signed in with a bearer session."""
    invitation = _ok(
        world,
        "POST",
        "/api/accounts/invitations",
        world.headers,
        json={
            "email": RECIPIENT_EMAIL,
            "account_role": "member",
            "membership": {"project_id": world.project_id, "role": "contributor"},
        },
    )
    world.client.post(
        "/api/accounts/invitations/acceptance",
        json={
            "acceptance_token": at(invitation, "acceptance_token"),
            "password": PASSWORD,
            "display_name": "Bea Fictional",
        },
    ).raise_for_status()
    verify_and_approve(world.client, RECIPIENT_EMAIL, world.headers)
    session = world.client.post(
        "/api/accounts/sessions",
        json={"email": RECIPIENT_EMAIL, "password": PASSWORD, "transport": "bearer"},
    )
    session.raise_for_status()
    members = each(_ok(world, "GET", f"/api/projects/{world.project_id}/members", world.headers))
    (user_id,) = (
        str(at(member, "user", "id"))
        for member in members
        if at(member, "user", "display_name") == "Bea Fictional"
    )
    return user_id, {"Authorization": f"Bearer {session.json()['session_token']}"}


def test_incoming_host_offers_follow_permissions_and_close_when_decided(
    api_world: ApiWorld,
) -> None:
    world = api_world
    recipient, recipient_headers = _recipient(world)
    offer = _ok(
        world,
        "POST",
        f"/api/threads/{world.thread_id}/host-offers",
        world.headers,
        json={"to_user": recipient},
    )
    offer_id = str(at(offer, "offer_id"))

    (incoming,) = each(_ok(world, "GET", "/api/host-offers", recipient_headers))
    assert at(incoming, "offer_id") == offer_id
    assert at(incoming, "thread_title") == "Annotate the fictional entry"
    assert at(incoming, "project_id") == world.project_id
    assert at(incoming, "from_display_name") == "Ada Fictional"
    assert _ok(world, "GET", "/api/host-offers", world.headers) == []
    own = each(_ok(world, "GET", f"/api/threads/{world.thread_id}/host-offers", world.headers))
    assert [at(item, "offer_id") for item in own] == [offer_id]
    assert _ok(world, "GET", f"/api/threads/{world.thread_id}/host-offers", recipient_headers) == []

    _ok(world, "DELETE", f"/api/projects/{world.project_id}/members/{recipient}", world.headers)
    assert _ok(world, "GET", "/api/host-offers", recipient_headers) == [], "project not readable"
    _ok(
        world,
        "POST",
        f"/api/projects/{world.project_id}/members",
        world.headers,
        json={"user_id": recipient, "role": "contributor"},
    )
    assert len(each(_ok(world, "GET", "/api/host-offers", recipient_headers))) == 1

    _ok(world, "POST", f"/api/host-offers/{offer_id}/decline", recipient_headers)
    assert _ok(world, "GET", "/api/host-offers", recipient_headers) == []
    assert _ok(world, "GET", f"/api/threads/{world.thread_id}/host-offers", world.headers) == []


def test_list_thread_connector_address_and_last_seen(api_world: ApiWorld) -> None:
    world = api_world
    (listed,) = each(_ok(world, "GET", f"/api/projects/{world.project_id}/threads", world.headers))
    thread = _ok(world, "GET", f"/api/threads/{world.thread_id}", world.headers)
    assert at(listed, "last_entry_number") == at(thread, "last_entry_number")
    assert at(listed, "open_turn") is None
    assert at(listed, "last_turn_failed") is False
    assert at(thread, "agent_mention") == "@agent"
    address = _ok(world, "GET", "/api/connectors/server-address", world.headers)
    assert address == {"origin": SERVER_ORIGIN}

    def status() -> object:
        (connector,) = each(_ok(world, "GET", "/api/connectors", world.headers))
        return at(connector, "status")

    assert at(status(), "last_seen_at") is None, "never connected"
    with connected_connector(world):
        assert at(status(), "online") is True
        assert at(status(), "last_seen_at") is not None
    assert at(status(), "online") is False
    assert at(status(), "last_seen_at") is not None, "kept after the connection ended"


def test_a_readable_project_can_be_followed_on_the_browser_socket(api_world: ApiWorld) -> None:
    world = api_world
    headers = {"origin": "http://testserver", "cookie": world.cookie}
    with world.client.websocket_connect("/api/threads/live", headers=headers) as live:
        live.send_json({"type": "subscribe_project", "project_id": world.project_id, "limit": 20})
        listed = receive_until(live, "thread_list")
        assert [at(item, "thread_id") for item in each(listed, "threads")] == [world.thread_id]

        world.client.post(
            f"/api/threads/{world.thread_id}/messages",
            json={"text": "A fictional note", "client_message_id": "note-listed"},
            headers=world.headers,
        ).raise_for_status()
        changed = receive_until(live, "thread_listed")
        assert at(changed, "thread", "thread_id") == world.thread_id

        unknown = str(ProjectId.generate())
        live.send_json({"type": "subscribe_project", "project_id": unknown, "limit": 20})
        assert each(receive_until(live, "thread_list"), "threads") == [], "nothing to list"
        live.send_json({"type": "subscribe_project", "project_id": "not-an-id", "limit": 20})
        error = receive_until(live, "error")
        assert at(error, "project_id") == "not-an-id"
        assert at(error, "thread_id") is None


def test_the_fork_point_read_names_the_bindings_a_fork_there_inherits(
    api_world: ApiWorld,
) -> None:
    """RF-04: the fork dialog reads the bindings and Workflow at the chosen entry."""
    point = _ok(
        api_world,
        "GET",
        f"/api/threads/{api_world.thread_id}/fork-point?at_entry=1",
        api_world.headers,
    )
    assert point == {
        "at_entry": 1,
        "bindings": api_world.thread_body["bindings"],
        "workflow": api_world.thread_body["workflow"],
    }
    outside = api_world.client.get(
        f"/api/threads/{api_world.thread_id}/fork-point?at_entry=999", headers=api_world.headers
    )
    assert outside.status_code == 409
    assert outside.json()["code"] == "invalid_fork_point"


def test_the_fork_preview_shows_the_fork_and_writes_nothing(api_world: ApiWorld) -> None:
    """D37: the dialog's preview comes from the fork's own plan, through a route that
    writes nothing."""
    thread = f"/api/threads/{api_world.thread_id}"
    before = _ok(api_world, "GET", thread, api_world.headers)
    preview = _ok(
        api_world, "POST", f"{thread}/fork-preview", api_world.headers, json={"at_entry": 1}
    )
    assert isinstance(preview, dict)
    assert preview["at_entry"] == 1
    assert preview["bindings"] == api_world.thread_body["bindings"]
    assert isinstance(preview["steps"], list)
    assert preview["kept_input_changes"] == []
    after = _ok(api_world, "GET", thread, api_world.headers)
    assert isinstance(before, dict)
    assert isinstance(after, dict)
    assert after["last_entry_number"] == before["last_entry_number"]


def test_settling_and_snoozing_place_a_thread_in_the_callers_list_only(
    api_world: ApiWorld,
) -> None:
    """F44: settling and snoozing are the caller's own; another member's list stays as it
    was. Moves outside the placement's state machine and a snooze into the past are refused."""
    world = api_world
    _, recipient_headers = _recipient(world)
    place = f"/api/threads/{world.thread_id}/placement"
    placements = f"/api/projects/{world.project_id}/thread-placements"

    settled = _ok(world, "POST", place, world.headers, json={"event": "settle"})
    assert at(settled, "state") == "settled"
    (listed,) = each(_ok(world, "GET", placements, world.headers))
    assert at(listed, "thread_id") == world.thread_id
    assert _ok(world, "GET", placements, recipient_headers) == []

    snooze_again = world.client.post(
        place,
        headers=world.headers,
        json={"event": "snooze", "snoozed_until": "2099-01-01T09:00:00Z"},
    )
    assert snooze_again.status_code == 409
    assert snooze_again.json()["code"] == "illegal_state_transition"
    _ok(world, "POST", place, world.headers, json={"event": "unsettle"})
    assert _ok(world, "GET", placements, world.headers) == []

    past = world.client.post(
        place,
        headers=world.headers,
        json={"event": "snooze", "snoozed_until": "2001-01-01T09:00:00Z"},
    )
    assert past.status_code == 422
    snoozed = _ok(
        world,
        "POST",
        place,
        recipient_headers,
        json={"event": "snooze", "snoozed_until": "2099-01-01T09:00:00Z"},
    )
    assert at(snoozed, "state") == "snoozed"
    assert at(snoozed, "snoozed_until") == "2099-01-01T09:00:00Z"
    assert _ok(world, "GET", placements, world.headers) == []
    _ok(world, "POST", place, recipient_headers, json={"event": "wake"})
    assert _ok(world, "GET", placements, recipient_headers) == []
    only_the_log = world.client.post(place, headers=world.headers, json={"event": "thread_asked"})
    assert only_the_log.status_code == 422
