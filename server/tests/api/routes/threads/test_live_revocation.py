"""A browser loses its live stream after logout or project membership removal (L-4)."""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.sync.client import connect

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import compact_json_text
from dmw.threads import ThreadsModule
from tests.api.account_signup import verify_and_approve
from tests.api.browser_tab import tab_headers
from tests.api.companion_live import serve_dmw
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
from tests.support import unused_local_port

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from starlette.testclient import WebSocketTestSession

    from dmw.kernel.config import DmwSettings

pytestmark = pytest.mark.mongo_integration

LIVE_LOGGER = "dmw.api.routes.threads.live_socket"


@pytest.fixture
def settings(tmp_path: Path) -> Iterator[DmwSettings]:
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
        yield settings
    finally:
        release_test_database(settings)


@pytest.fixture
def world(settings: DmwSettings) -> Iterator[ApiWorld]:
    with TestClient(create_app(settings)) as client:
        yield build_api_world(client)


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


def test_a_lost_project_and_run_are_refused_on_the_next_socket_which_stays_open(
    world: ApiWorld,
) -> None:
    """Spec: T-15: the tab whose socket a loss closed (4403) connects again and asks for all it
    follows. What it lost is refused by itself and never followed, so the loss closes no
    second socket."""
    cookie, user_id, _, tag = _member_session(world)
    contributors = project_group_id(
        world.client, world.headers, world.project_id, SystemGroup.CONTRIBUTORS
    )
    removed = world.client.delete(
        f"/api/accounts/groups/{contributors}/members/{user_id}", headers=world.headers
    )
    assert removed.status_code == 204, removed.text
    with world.client.websocket_connect(
        f"/api/threads/live?dmw_session={tag}",
        headers={"origin": "http://testserver", "cookie": cookie},
    ) as live:
        lost = (
            {"type": "subscribe_project", "project_id": world.project_id, "limit": 20},
            {"type": "subscribe", "thread_id": world.thread_id, "after_entry": 0},
        )
        # Twice: each message checks every followed project and Run first (`_recheck`).
        for message in (*lost, *lost):
            live.send_json(message)
            answer = live.receive_json()
            assert answer["type"] == "error"
            assert answer["problem"]["code"] == "resource_not_found"


def test_a_foreign_origin_is_refused_before_the_socket_opens(settings: DmwSettings) -> None:
    """Spec: T-15: a page of another origin gets HTTP 403 in place of the upgrade, never a close
    code, so 4403 from an open socket always means a loss of access. The same session connects
    from the server's own origin. Over a real WebSocket, as a browser connects."""
    with TestClient(create_app(settings)) as client:
        cookie, tag = _administrator_cookie_session(build_api_world(client))
    port = unused_local_port()
    live = f"ws://127.0.0.1:{port}/api/threads/live?dmw_session={tag}"
    with serve_dmw(settings, port=port):
        foreign = {"Origin": "https://elsewhere.invalid", "Cookie": cookie}
        with pytest.raises(InvalidStatus) as refused:
            connect(live, additional_headers=foreign, open_timeout=10)
        assert refused.value.response.status_code == 403
        own = {"Origin": f"http://127.0.0.1:{port}", "Cookie": cookie}
        with connect(live, additional_headers=own, open_timeout=10) as socket:
            socket.send(compact_json_text({"type": "no_such_message"}))
            assert json.loads(socket.recv(timeout=10))["type"] == "error"


def test_a_tab_hears_over_a_real_socket_whether_its_session_goes_on(
    settings: DmwSettings,
) -> None:
    """Spec: Sol re-checks 3 to 6: the live stream's upgrade names the tab's session in the
    `dmw_session` query parameter. A browser reads a close code only from an opened socket
    and retries a failed handshake, so: when the tab's session can't be read (another sign-in
    replaced the cookie, or the cookie is gone), the upgrade is accepted and closed at once
    with 4401, and the tab ends its session. When the upgrade names none, as a tab of a build
    from before tags does, the handshake fails, and that tab retries, keeping its session.
    The tab's own session opens the stream. Over a real WebSocket, as a browser connects."""
    with TestClient(create_app(settings)) as client:
        world = build_api_world(client)
        _, first_tag = _administrator_cookie_session(world)
        second_cookie, second_tag = _administrator_cookie_session(world)
    # One application at a time holds the server's local stores: the browser's server starts
    # once this one has stopped. The sessions and the Thread are in the database.
    port = unused_local_port()
    origin = f"http://127.0.0.1:{port}"
    live = f"ws://127.0.0.1:{port}/api/threads/live"
    with serve_dmw(settings, port=port):
        for ended, cookie in ((first_tag, second_cookie), (second_tag, None)):
            headers = {"Origin": origin} | ({} if cookie is None else {"Cookie": cookie})
            with connect(f"{live}?dmw_session={ended}", additional_headers=headers) as socket:
                with pytest.raises(ConnectionClosed) as closed:
                    socket.recv(timeout=10)
                assert closed.value.rcvd is not None
                assert closed.value.rcvd.code == 4401
        browser = {"Origin": origin, "Cookie": second_cookie}
        with pytest.raises(InvalidStatus):
            connect(live, additional_headers=browser, open_timeout=10)
        with connect(f"{live}?dmw_session={second_tag}", additional_headers=browser) as socket:
            subscribe = {"type": "subscribe", "thread_id": world.thread_id, "after_entry": 0}
            socket.send(compact_json_text(subscribe))
            # Each answer comes within the timeout until the entries do.
            while json.loads(socket.recv(timeout=10))["type"] != "entries":
                pass


def test_each_refused_connection_is_logged_by_its_kind_and_names_nobody(
    world: ApiWorld, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: T-15: the server logs each refused live connection with its `kind`, so they can be
    counted, and nothing else about it; a connection it takes leaves no such line."""
    first_cookie, first_tag = _administrator_cookie_session(world)
    second_cookie, second_tag = _administrator_cookie_session(world)
    own = "http://testserver"
    caplog.set_level(logging.INFO, logger=LIVE_LOGGER)

    def logged(origin: str | None, cookie: str | None, tag: str | None) -> list[object]:
        caplog.clear()
        named = {"origin": origin, "cookie": cookie}
        headers = {name: value for name, value in named.items() if value is not None}
        query = "" if tag is None else f"?dmw_session={tag}"
        with (
            pytest.raises(WebSocketDisconnect),
            world.client.websocket_connect(f"/api/threads/live{query}", headers=headers) as live,
        ):
            live.receive_json()
        lines = [record for record in caplog.records if record.name == LIVE_LOGGER]
        assert {line.getMessage() for line in lines} == {"Live connection refused"}
        return [vars(line)["dmw_fields"] for line in lines]

    assert logged("https://elsewhere.invalid", first_cookie, first_tag) == [
        {"kind": "origin_refused"}
    ]
    assert logged(None, first_cookie, first_tag) == [{"kind": "origin_refused"}]
    assert logged(own, None, first_tag) == [{"kind": "session_ended"}]
    assert logged(own, second_cookie, first_tag) == [{"kind": "another_session"}]
    assert logged(own, second_cookie, None) == [{"kind": "session_tag_required"}]

    caplog.clear()
    headers = {"origin": own, "cookie": second_cookie}
    with world.client.websocket_connect(
        f"/api/threads/live?dmw_session={second_tag}", headers=headers
    ) as live:
        live.send_json({"type": "no_such_message"})
        receive_until(live, "error")
    assert [record for record in caplog.records if record.name == LIVE_LOGGER] == []

    async def unreachable(_threads: ThreadsModule) -> None:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The fictional database is down.")

    monkeypatch.setattr(ThreadsModule, "ensure_storage_ready", unreachable)
    assert logged(own, second_cookie, second_tag) == [{"kind": "dependency_unavailable"}]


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
