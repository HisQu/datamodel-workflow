"""A browser loses its live stream after logout or project membership removal (L-4)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from tests.api.account_signup import verify_and_approve
from tests.api.browser_tab import tab_headers
from tests.api.project_groups import join_project_group, project_group_id
from tests.api.threads_setup import (
    EMAIL,
    PASSWORD,
    SERVER_ORIGIN,
    ApiWorld,
    build_api_world,
    receive_until,
)
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from starlette.testclient import WebSocketTestSession

pytestmark = pytest.mark.mongo_integration


@pytest.fixture
def world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=f"""
        [threads.connector_hub]
        public_origin = "{SERVER_ORIGIN}"
        [threads.live_updates]
        session_recheck_seconds = 1
    """,
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


def _member_session(world: ApiWorld) -> tuple[str, str, str, str]:
    """A member's new cookie session: its cookie, the member's ID, its CSRF token and tag."""
    email = "bea.fictional@example.invalid"
    invitation = world.client.post(
        "/api/accounts/invitations",
        headers=world.headers,
        json={"email": email, "account_role": "member"},
    )
    assert invitation.status_code == 201, invitation.text
    accepted = world.client.post(
        "/api/accounts/invitations/acceptance",
        json={
            "acceptance_token": invitation.json()["acceptance_token"],
            "password": PASSWORD,
            "display_name": "Bea Fictional",
        },
    )
    assert accepted.status_code == 201, accepted.text
    verify_and_approve(world.client, email, world.headers)
    join_project_group(
        world.client,
        world.headers,
        world.project_id,
        SystemGroup.CONTRIBUTORS,
        accepted.json()["user"]["id"],
    )
    login = world.client.post(
        "/api/accounts/sessions", json={"email": email, "password": PASSWORD, "transport": "cookie"}
    )
    assert login.status_code == 201, login.text
    cookie = f"dmw_session={login.cookies['dmw_session']}"
    world.client.cookies.clear()
    session = login.json()["session"]
    return cookie, session["user"]["id"], session["csrf_token"], session["session_tag"]


def _receive_until_closed(live: WebSocketTestSession) -> None:
    while True:
        live.receive_json()


@pytest.mark.parametrize("subscription", ["thread", "project"])
@pytest.mark.parametrize("trigger", ["idle", "message"])
@pytest.mark.parametrize("revocation", ["session", "membership"])
def test_revocation_closes_live_subscriptions(
    world: ApiWorld, subscription: str, trigger: str, revocation: str
) -> None:
    cookie, user_id, csrf, tag = _member_session(world)
    headers = {"origin": "http://testserver", "cookie": cookie}
    with world.client.websocket_connect(
        f"/api/threads/live?dmw_session={tag}", headers=headers
    ) as live:
        if subscription == "thread":
            live.send_json({"type": "subscribe", "thread_id": world.thread_id, "after_entry": 0})
            receive_until(live, "entries")
        else:
            live.send_json(
                {"type": "subscribe_project", "project_id": world.project_id, "limit": 20}
            )
            receive_until(live, "thread_list")
        if revocation == "session":
            removed = world.client.delete(
                "/api/accounts/sessions/current",
                headers={"cookie": cookie, **tab_headers(tag, csrf_token=csrf)},
            )
        else:
            contributors = project_group_id(
                world.client, world.headers, world.project_id, SystemGroup.CONTRIBUTORS
            )
            removed = world.client.delete(
                f"/api/accounts/groups/{contributors}/members/{user_id}", headers=world.headers
            )
        assert removed.status_code == 204, removed.text
        if trigger == "message":
            live.send_json({"type": "unsubscribe_project", "project_id": world.project_id})
        with pytest.raises(WebSocketDisconnect) as closed:
            _receive_until_closed(live)
        assert closed.value.code == (4401 if revocation == "session" else 4403)


def test_a_live_stream_opens_only_for_the_session_the_tab_knows(world: ApiWorld) -> None:
    """Spec: Sol re-checks 3 to 5: the live stream's upgrade names the tab's session in the
    `dmw_session` query parameter. When another sign-in replaced the cookie, it is refused as
    an ended session (4401). When it names none, as a tab of a build from before tags does, it
    is refused with its own code (4400), which that build retries instead of ending its
    session. The tab's own session opens it."""
    _, first_tag = _administrator_cookie_session(world)
    second_cookie, second_tag = _administrator_cookie_session(world)
    headers = {"origin": "http://testserver", "cookie": second_cookie}
    for refused_path, code in (
        (f"/api/threads/live?dmw_session={first_tag}", 4401),
        ("/api/threads/live", 4400),
    ):
        # The upgrade is refused before it is accepted, so opening the stream raises.
        with (
            pytest.raises(WebSocketDisconnect) as refused,
            world.client.websocket_connect(refused_path, headers=headers),
        ):
            pytest.fail(f"the live stream opened for {refused_path}")
        assert refused.value.code == code
    with world.client.websocket_connect(
        f"/api/threads/live?dmw_session={second_tag}", headers=headers
    ) as live:
        live.send_json({"type": "subscribe", "thread_id": world.thread_id, "after_entry": 0})
        receive_until(live, "entries")


def _administrator_cookie_session(world: ApiWorld) -> tuple[str, str]:
    """A new cookie session of the administrator: its cookie and its session tag."""
    login = world.client.post(
        "/api/accounts/sessions", json={"email": EMAIL, "password": PASSWORD, "transport": "cookie"}
    )
    assert login.status_code == 201, login.text
    cookie = f"dmw_session={login.cookies['dmw_session']}"
    world.client.cookies.clear()
    tag: str = login.json()["session"]["session_tag"]
    return cookie, tag
