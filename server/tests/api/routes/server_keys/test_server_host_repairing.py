"""A person's server host follows the key-use grant, not its device (PRV-178, ADR-0023): when
their password change, a reset or a revoke by hand ends the host's device with their
connectors, the next sync pairs a new one, and the host is back online, authenticated by the
hub as any connector is. A host whose device was revoked before the server started comes back
at the server's first sync. Fictional people and passwords; no key is needed for a host."""

from __future__ import annotations

import base64
import contextlib
import os
import time
from typing import TYPE_CHECKING, Final
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import EmailTemplate, RecordingEmailSender
from dmw.api.application import create_app
from dmw.api.resources import ApplicationResources
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import compact_json_text
from dmw.threads.server_keys import hosts as server_hosts
from dmw.threads.server_keys.hosts import ServerKeyHosts
from dmw.threads.server_keys.server_host import ServerHost
from tests.api.threads_setup import EMAIL, PASSWORD, SERVER_ORIGIN, build_api_world
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
    from tests.support import JsonLogCapture

pytestmark = pytest.mark.mongo_integration

NEW_PASSWORD: Final = "a different fictional passphrase"  # noqa: S105 - fictional
ONLINE_WITHIN_SECONDS: Final = 15.0


@pytest.fixture(autouse=True)
def no_background_rounds(monkeypatch: pytest.MonkeyPatch) -> None:
    """The background loop syncs at start only: the tests sync by hand, so it cannot repair
    first and hide the case they make."""
    monkeypatch.setattr(server_hosts, "SYNC_INTERVAL_SECONDS", 3600.0)


@pytest.fixture
def settings(tmp_path: Path) -> Iterator[DmwSettings]:
    kek = tmp_path / "server-kek"
    kek.write_text(base64.b64encode(os.urandom(32)).decode(), encoding="utf-8")
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=f"""
        [threads.connector_hub]
        public_origin = "{SERVER_ORIGIN}"
        [vault]
        key_encryption_key_file = {compact_json_text(kek.as_posix())}
        """,
    )
    try:
        yield settings
    finally:
        release_test_database(settings)


def _resources(client: TestClient) -> ApplicationResources:
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    return resources


def _sync(client: TestClient) -> None:
    """One sync of the server hosts, as the background task runs every 30 s."""
    server_keys = _resources(client).server_keys
    assert server_keys is not None
    assert client.portal is not None
    client.portal.call(server_keys.sync_hosts)


def _hosts(client: TestClient, headers: dict[str, str]) -> list[object]:
    listed = client.get("/api/connectors", headers=headers)
    assert listed.status_code == 200, listed.text
    return [connector for connector in each(listed.json()) if at(connector, "hosted_by_server")]


def _online_host(
    client: TestClient, headers: dict[str, str], *, evidence: Callable[[], str] = str
) -> str:
    """The person's one active server host, once the hub has authenticated it: its ID. If
    none comes, the failure says the hosts and `evidence`."""
    deadline = time.monotonic() + ONLINE_WITHIN_SECONDS
    while time.monotonic() < deadline:
        for host in _hosts(client, headers):
            if at(host, "state") == "active" and at(host, "status", "online") is True:
                return str(at(host, "connector_id"))
        time.sleep(0.05)
    pytest.fail(f"no server host came online: {_hosts(client, headers)}{evidence()}")


def _stored_host(client: TestClient, headers: dict[str, str]) -> str:
    """The connector the server keeps as the person's host, as the administrators' page reads it."""
    overview = client.get("/api/server-keys", headers=headers)
    assert overview.status_code == 200, overview.text
    (host,) = each(overview.json(), "hosts")
    return str(at(host, "connector_id"))


def _key_user(client: TestClient, headers: dict[str, str], project_id: str) -> None:
    """The administrator joins a project group whose rule lets it use the server's keys."""
    group = client.post(
        f"/api/projects/{project_id}/groups", json={"name": "Fictional key users"}, headers=headers
    )
    assert group.status_code == 201, group.text
    group_id = group.json()["group_id"]
    administrator = next(
        user
        for user in each(client.get("/api/accounts/users", headers=headers).json())
        if at(user, "email") == EMAIL
    )
    added = client.post(
        f"/api/accounts/groups/{group_id}/members",
        json={"user_id": at(administrator, "id")},
        headers=headers,
    )
    assert added.status_code == 204, added.text
    granted = client.put(
        f"/api/accounts/groups/{group_id}/grants",
        json={
            "grants": [{"permission": "server_keys"}],
            "reason": "Fictional: the research group's key users.",
        },
        headers=headers,
    )
    assert granted.status_code == 204, granted.text


def _bearer(client: TestClient, password: str) -> dict[str, str]:
    signed_in = client.post(
        "/api/accounts/sessions",
        json={"email": EMAIL, "password": password, "transport": "bearer"},
    )
    assert signed_in.status_code == 201, signed_in.text
    return {"Authorization": f"Bearer {signed_in.json()['session_token']}"}


def _change_password(client: TestClient, headers: dict[str, str]) -> dict[str, str]:
    changed = client.put(
        "/api/accounts/users/me/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=headers,
    )
    assert changed.status_code == 204, changed.text
    return headers  # The session that changed it stays (PRV-174).


def _reset_password(client: TestClient, _headers: dict[str, str]) -> dict[str, str]:
    asked = client.post("/api/accounts/password-resets", json={"email": EMAIL})
    assert asked.status_code == 202, asked.text
    accounts = _resources(client).accounts
    assert client.portal is not None
    client.portal.call(accounts.email_outbox.wait_until_sent)
    sender = accounts.email_sender
    assert isinstance(sender, RecordingEmailSender)
    link = next(
        mail.link
        for mail in reversed(sender.recorded)
        if mail.template is EmailTemplate.PASSWORD_RESET
    )
    reset = client.post(
        "/api/accounts/password-resets/confirmation",
        json={"token": parse_qs(urlsplit(link).query)["token"][0], "new_password": NEW_PASSWORD},
    )
    assert reset.status_code == 204, reset.text
    return _bearer(client, NEW_PASSWORD)  # A reset ends every session.


@pytest.mark.parametrize("ending", [_change_password, _reset_password], ids=["change", "reset"])
def test_a_credential_change_ends_the_hosts_device_and_the_next_sync_pairs_it_again(
    settings: DmwSettings, ending: Callable[[TestClient, dict[str, str]], dict[str, str]]
) -> None:
    with TestClient(create_app(settings)) as client:
        world = build_api_world(client)
        _key_user(client, world.headers, world.project_id)
        _sync(client)
        first = _online_host(client, world.headers)

        headers = ending(client, world.headers)
        states = {at(host, "connector_id"): at(host, "state") for host in _hosts(client, headers)}
        assert states[first] == "revoked"

        _sync(client)
        second = _online_host(client, headers)
        assert second != first
        # The old device keeps its record, revoked; the page lists only active ones.
        states = {at(host, "connector_id"): at(host, "state") for host in _hosts(client, headers)}
        assert states == {first: "revoked", second: "active"}
        assert _stored_host(client, headers) == second


def test_a_host_revoked_by_hand_before_the_server_starts_is_back_at_its_first_sync(
    settings: DmwSettings, monkeypatch: pytest.MonkeyPatch, json_logs: JsonLogCapture
) -> None:
    """The first sync is the first that finishes: a round that fails because the server's
    database client has not found the database yet repairs nothing and is tried again."""
    original_sync = ServerKeyHosts.sync_hosts
    finished: list[None] = []

    async def last_once_finished(hosts: ServerKeyHosts) -> None:
        await original_sync(hosts)
        finished.append(None)
        monkeypatch.setattr(server_hosts, "SYNC_INTERVAL_SECONDS", 3600.0)

    def rounds_and_log() -> str:
        """Why no host is online: how many rounds finished (two are the first server's) and
        what the server hosts logged, tracebacks included."""
        logged = [
            compact_json_text(entry)
            for entry in json_logs.entries()
            if str(entry["logger"]).startswith("dmw.threads.server_keys")
        ]
        return f"\nrounds finished: {len(finished)}\nserver hosts logged:\n" + "\n".join(logged)

    @contextlib.contextmanager
    def server_after_its_first_sync() -> Iterator[TestClient]:
        """A server whose loop has finished one round, its only one: failed rounds before it
        are tried again at once, and no request is sent before the database answers."""
        before = len(finished)
        monkeypatch.setattr(server_hosts, "SYNC_INTERVAL_SECONDS", 0.05)
        with TestClient(create_app(settings)) as client:
            deadline = time.monotonic() + ONLINE_WITHIN_SECONDS
            while len(finished) == before and time.monotonic() < deadline:
                time.sleep(0.05)
            assert len(finished) == before + 1, rounds_and_log()
            yield client

    monkeypatch.setattr(ServerKeyHosts, "sync_hosts", last_once_finished)
    # The first server's loop is over before the host exists, so only the second repairs.
    with server_after_its_first_sync() as client:
        world = build_api_world(client)
        _key_user(client, world.headers, world.project_id)
        _sync(client)
        first = _online_host(client, world.headers)
        revoked = client.delete(f"/api/connectors/{first}", headers=world.headers)
        assert revoked.status_code == 200, revoked.text
        headers = world.headers

    # The stored state the server meets on live: a host record whose device is revoked.
    with server_after_its_first_sync() as client:
        second = _online_host(client, headers, evidence=rounds_and_log)
        assert second != first
        states = {at(host, "connector_id"): at(host, "state") for host in _hosts(client, headers)}
        assert states == {first: "revoked", second: "active"}
        assert _stored_host(client, headers) == second


@pytest.mark.parametrize(
    "failure",
    [
        DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Fictional: the database went away."),
        ConnectionError("Fictional: the hub answered on the closed socket."),
    ],
    ids=["cleanup", "closed-socket"],
)
def test_a_host_that_fails_to_stop_holds_up_no_repair(
    settings: DmwSettings, monkeypatch: pytest.MonkeyPatch, failure: Exception
) -> None:
    """Review findings: a host whose stop fails (its connection's cleanup failed, or the hub
    answered a handshake on the socket the stop had closed) is taken out of the table all the
    same, and the same sync pairs its replacement. The failing stop is a double; the rest is
    the real path."""
    original_stop = ServerHost.stop
    failures: list[str] = []

    async def stop_failing_once(host: ServerHost) -> None:
        if not failures:
            failures.append(str(host.connector_id))
            raise failure
        await original_stop(host)

    with TestClient(create_app(settings)) as client:
        world = build_api_world(client)
        _key_user(client, world.headers, world.project_id)
        _sync(client)
        first = _online_host(client, world.headers)
        revoked = client.delete(f"/api/connectors/{first}", headers=world.headers)
        assert revoked.status_code == 200, revoked.text
        monkeypatch.setattr(ServerHost, "stop", stop_failing_once)

        _sync(client)
        assert failures == [first]
        second = _online_host(client, world.headers)
        assert second != first
        assert _stored_host(client, world.headers) == second


def test_the_hosts_loop_outlives_a_round_that_fails(
    settings: DmwSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A round that fails with something other than a DmwError is logged and the next round
    runs: the loop alone, with no sync by hand, brings the host online. The failure is a
    double; the rest is the real path."""
    original_sync = ServerKeyHosts.sync_hosts
    rounds: list[str] = []

    async def failing_once(hosts: ServerKeyHosts) -> None:
        rounds.append("failed" if not rounds else "ran")
        if rounds == ["failed"]:
            message = "Fictional: a round broke."
            raise RuntimeError(message)
        await original_sync(hosts)

    monkeypatch.setattr(ServerKeyHosts, "sync_hosts", failing_once)
    monkeypatch.setattr(server_hosts, "SYNC_INTERVAL_SECONDS", 0.05)
    with TestClient(create_app(settings)) as client:
        world = build_api_world(client)
        _key_user(client, world.headers, world.project_id)
        _online_host(client, world.headers)
    assert rounds[0] == "failed"
    assert "ran" in rounds
