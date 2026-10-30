"""Server keys end to end (ADR-0023, MA-C4, built provisionally): an account administrator
approves a group for the server's keys, a project names it, and an administrator adds a key;
the group member's "DMW server" host runs a Thread's turn through the real GTA
(`completion.tool_loop`) against a fictional provider and DMW's MCP endpoint; the key's budget
stops the next turn; leaving the group takes the host offline; and a canary key never shows
up anywhere it must not.

The server runs the pinned GTA through `uv tool run` (it needs uv and SSH access to
HisQu/GTA, as the connector's tests do), under uvicorn on a free local port, so GTA can
reach its MCP endpoint.
"""

from __future__ import annotations

import base64
import logging
import os
import secrets
import shutil
import socket
import threading
import time
import urllib.parse
from typing import TYPE_CHECKING, Final, override

import httpx2
import pymongo
import pytest
import uvicorn

from dmw.api.application import create_app
from dmw.api.mcp import endpoint as mcp_endpoint
from dmw.kernel.json_forms import compact_json_text
from dmw.threads.server_keys.gta_client import GtaGateway
from dmw.threads.server_keys.server_host import InProcessSocket
from tests.api.fake_provider import ANSWER, FakeProvider
from tests.api.threads_setup import EMAIL, SERVER_ORIGIN, build_api_world
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.mongo_databases import TEST_MONGO_URL
from tests.support import at, each, facts_of, workflow_of

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from pydantic import JsonValue
    from pymongo.database import Database
    from starlette.requests import Request
    from starlette.responses import Response

    from dmw.kernel.config import DmwSettings
    from dmw.threads.server_keys.gta_client import _Running

pytestmark = pytest.mark.mongo_integration

CANARY: Final = f"sk-dmwcanary-{secrets.token_hex(12)}"
ROUTE: Final = "fictional-route"
MAXIMUM_TOOL_ROUNDS: Final = 3


class Capture:
    """Everything the canary must stay out of, as text."""

    def __init__(self) -> None:
        self.texts: list[str] = []
        self.lock = threading.Lock()

    def add(self, text: str) -> None:
        with self.lock:
            self.texts.append(text)

    def leaks(self) -> list[str]:
        forms = {
            CANARY,
            base64.b64encode(CANARY.encode()).decode(),
            base64.urlsafe_b64encode(CANARY.encode()).decode().rstrip("="),
            CANARY.encode().hex(),
            urllib.parse.quote(CANARY),
            *(CANARY[start : start + 12] for start in range(len(CANARY) - 11)),
        }
        with self.lock:
            joined = "\n".join(self.texts)
        return sorted(form for form in forms if form in joined)


class _LogCapture(logging.Handler):
    def __init__(self, capture: Capture) -> None:
        super().__init__(level=logging.DEBUG)
        self.capture = capture

    @override
    def emit(self, record: logging.LogRecord) -> None:
        self.capture.add(f"{record.getMessage()} {record.__dict__!r} {record.exc_text or ''}")


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _settings(tmp_path: Path, port: int) -> DmwSettings:
    kek = tmp_path / "server-kek"
    kek.write_text(base64.b64encode(os.urandom(32)).decode(), encoding="utf-8")
    # The fictional provider lists no context window; the operator asserts it, as for any
    # API route (CAP-1).
    overrides = tmp_path / "capability-overrides.toml"
    overrides.write_text(
        "\n".join(
            f"""
            [[overrides]]
            route_kind = "api_key"
            route_match = "127.0.0.1:*"
            model_match = "fictional-*"
            key = "{key}"
            value = {value}
            note = "The fictional provider's models."
            """
            for key, value in (("text", "true"), ("context_tokens", "128000"))
        ),
        encoding="utf-8",
    )
    return mongo_test_settings(
        tmp_path,
        extra_configuration=f"""
        [threads]
        default_maximum_tool_rounds = {MAXIMUM_TOOL_ROUNDS}
        capability_overrides_file = {compact_json_text(overrides.as_posix())}
        [threads.connector_hub]
        public_origin = "{SERVER_ORIGIN}"
        [vault]
        key_encryption_key_file = {compact_json_text(kek.as_posix())}
        [threads.server_keys]
        gta_cache_directory = {compact_json_text((tmp_path / "gta-cache").as_posix())}
        mcp_url = "http://127.0.0.1:{port}/api/mcp"
        idle_stop_seconds = 30
        """,
    )


@pytest.fixture
def capture(monkeypatch: pytest.MonkeyPatch) -> Iterator[Capture]:
    """Records logs, hub frames both ways, GTA's output and MCP traffic."""
    captured = Capture()
    handler = _LogCapture(captured)
    root = logging.getLogger()
    root.addHandler(handler)
    previous_level = root.level
    root.setLevel(logging.INFO)

    original_send, original_deliver = InProcessSocket.send, InProcessSocket.deliver
    original_dispatch = GtaGateway._dispatch  # noqa: SLF001 - recording GTA's replies
    original_post = mcp_endpoint._handle_post  # noqa: SLF001 - recording MCP traffic

    async def send(self: InProcessSocket, text: str) -> None:
        captured.add(text)
        await original_send(self, text)

    def deliver(self: InProcessSocket, text: str) -> None:
        captured.add(text)
        original_deliver(self, text)

    def dispatch(running: _Running, message: dict[str, JsonValue]) -> None:
        captured.add(compact_json_text(message))
        original_dispatch(running, message)

    async def handle_post(request: Request) -> Response:
        captured.add((await request.body()).decode())
        response = await original_post(request)
        captured.add(bytes(response.body).decode())
        return response

    monkeypatch.setattr(InProcessSocket, "send", send)
    monkeypatch.setattr(InProcessSocket, "deliver", deliver)
    monkeypatch.setattr(GtaGateway, "_dispatch", staticmethod(dispatch))
    monkeypatch.setattr(mcp_endpoint, "_handle_post", handle_post)
    yield captured
    root.removeHandler(handler)
    root.setLevel(previous_level)


@pytest.fixture
def live(tmp_path: Path, capture: Capture) -> Iterator[tuple[httpx2.Client, DmwSettings]]:
    if shutil.which("uv") is None:
        pytest.skip("uv runs the pinned GTA; it is not on PATH")
    port = _free_port()
    settings = _settings(tmp_path, port)
    server = uvicorn.Server(
        uvicorn.Config(create_app(settings), host="127.0.0.1", port=port, log_level="warning")
    )
    runner = threading.Thread(target=server.run, daemon=True)
    runner.start()
    deadline = time.monotonic() + 30
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started

    def record(response: httpx2.Response) -> None:
        response.read()
        capture.add(response.text)

    try:
        with httpx2.Client(
            base_url=f"http://127.0.0.1:{port}", timeout=60, event_hooks={"response": [record]}
        ) as client:
            yield client, settings
    finally:
        server.should_exit = True
        runner.join(30)
        release_test_database(settings)


def _ok(response: httpx2.Response, status: int = 200) -> dict[str, JsonValue]:
    assert response.status_code == status, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


def _until(
    check: Callable[[], object],
    *,
    within: float = 60,
    describe: Callable[[], object] | None = None,
) -> object:
    deadline = time.monotonic() + within
    while time.monotonic() < deadline:
        found = check()
        if found:
            return found
        time.sleep(0.2)
    pytest.fail(f"timed out: {describe() if describe is not None else ''}")


def _finished(client: httpx2.Client, headers: dict[str, str], thread_id: str) -> list[object]:
    page = _ok(client.get(f"/api/threads/{thread_id}/entries", headers=headers))
    return [
        at(entry, "payload")
        for entry in each(page, "entries")
        if at(entry, "payload", "kind") == "turn_finished"
    ]


def _start_thread(
    world_body: dict[str, JsonValue],
    client: httpx2.Client,
    headers: dict[str, str],
    project_id: str,
    model: str,
) -> str:
    settings = facts_of(world_body)["settings"]
    assert isinstance(settings, dict)
    started = _ok(
        client.post(
            f"/api/projects/{project_id}/threads",
            json={
                "title": f"Fictional Thread on {model}",
                "workflow": workflow_of(world_body),
                "bindings": facts_of(world_body)["bindings"],
                "settings": {
                    **settings,
                    "route": {"kind": "api_key", "route_id": ROUTE, "model_id": model},
                    "permission_profile": "server_dmw_tools",
                },
                "client_request_id": f"server-key-{model}",
            },
            headers=headers,
        ),
        201,
    )
    return str(started["thread_id"])


def _attach(client: httpx2.Client, headers: dict[str, str], thread_id: str, host: str) -> None:
    _ok(
        client.post(
            f"/api/threads/{thread_id}/attach", json={"connector_id": host}, headers=headers
        )
    )


def _name_server_key_groups(
    client: httpx2.Client, headers: dict[str, str], project_id: str, groups: list[str]
) -> None:
    path = f"/api/projects/{project_id}/settings"
    rules = at(_ok(client.get(path, headers=headers)), "rules")
    assert isinstance(rules, dict)
    _ok(
        client.put(
            path,
            json={
                "rules": {**rules, "server_key_groups": groups},
                "reason": "Fictional: who runs on the server's keys.",
            },
            headers=headers,
        )
    )


def _approve_server_key_groups(
    client: httpx2.Client, headers: dict[str, str], groups: list[str]
) -> None:
    """An account administrator approves the groups for the server's keys (Q-SK-1)."""
    path = "/api/accounts/installation-settings"
    records = client.get(path, headers=headers).json()
    assert isinstance(records, list)
    current = at(records, -1, "settings")
    assert isinstance(current, dict)
    approved = client.put(
        path,
        json={
            "settings": {**current, "server_key_groups": groups},
            "reason": "Fictional: the research group's key users.",
        },
        headers=headers,
    )
    assert approved.status_code == 200, approved.text


def test_a_group_member_runs_turns_on_a_server_key_and_the_key_never_leaks(  # noqa: PLR0915
    live: tuple[httpx2.Client, DmwSettings], capture: Capture
) -> None:
    client, settings = live
    with FakeProvider() as provider:
        # The client makes the same calls as the TestClient the builder expects.
        world = build_api_world(client)  # type: ignore[arg-type]
        headers = world.headers
        administrator = next(
            user
            for user in each(client.get("/api/accounts/users", headers=headers).json())
            if at(user, "email") == EMAIL
        )
        group = _ok(
            client.post(
                "/api/accounts/groups", json={"name": "Fictional key users"}, headers=headers
            ),
            201,
        )
        added = client.post(
            f"/api/accounts/groups/{group['group_id']}/members",
            json={"user_id": at(administrator, "id")},
            headers=headers,
        )
        assert added.status_code == 204, added.text
        _approve_server_key_groups(client, headers, [str(group["group_id"])])
        _name_server_key_groups(client, headers, world.project_id, [str(group["group_id"])])

        key = _ok(
            client.post(
                "/api/server-keys/keys",
                json={
                    "route_id": ROUTE,
                    "api": "openai_compatible",
                    "base_url": provider.base_url,
                    "budget_calls": 100,
                    "budget_tokens": None,
                    "api_key": CANARY,
                },
                headers=headers,
            ),
            201,
        )
        assert key["hint"] == CANARY[-4:]
        assert key["models"] == ["fictional-leaky", "fictional-model"]
        hosts = each(_ok(client.get("/api/server-keys", headers=headers)), "hosts")
        assert [at(host, "user_id") for host in hosts] == [at(administrator, "id")]
        host_id = str(at(hosts, 0, "connector_id"))

        def server_host() -> object:
            for connector in each(client.get("/api/connectors", headers=headers).json()):
                report = at(connector, "status", "report")
                if (
                    at(connector, "connector_id") == host_id
                    and at(connector, "status", "online") is True
                    and isinstance(report, dict)
                    and each(report, "api_routes")
                ):
                    return connector
            return None

        listed_host = _until(server_host)
        assert at(listed_host, "device", "label") == "DMW server"
        # Not a PC: the setup guide and the picker's connect button look past it (F32).
        assert at(listed_host, "hosted_by_server") is True

        # A turn with one DMW tool call, through GTA, against the fictional provider.
        thread_id = _start_thread(
            world.thread_body, client, headers, world.project_id, "fictional-model"
        )
        _attach(client, headers, thread_id, host_id)
        # A server host runs other participants' turns too, each as its sender's (R2).
        overview = _ok(client.get(f"/api/threads/{thread_id}", headers=headers))
        assert at(overview, "facts", "serves_participants") is True

        result = at(
            _until(
                lambda: _finished(client, headers, thread_id),
                describe=lambda: (
                    client.get(f"/api/threads/{thread_id}/entries", headers=headers).text
                ),
            ),
            0,
        )
        assert at(result, "outcome") == "completed", at(result, "problem")
        assert at(result, "agent_messages") == [ANSWER]
        assert len(each(result, "usage", "records")) == 2
        assert at(result, "usage", "total", "input_tokens") == 22
        assert at(result, "provider_contact") == "confirmed"
        assert at(result, "usage", "records", 0, "payer") == {
            "user_id": at(administrator, "id"),
            "key_id": key["key_id"],
        }
        assert set(provider.authorizations) == {f"Bearer {CANARY}"}

        # A provider that echoes the key in its error: the turn fails, the key stays out.
        leaky = _start_thread(
            world.thread_body, client, headers, world.project_id, "fictional-leaky"
        )
        _attach(client, headers, leaky, host_id)
        failed = _until(lambda: _finished(client, headers, leaky))
        assert at(failed, 0, "outcome") == "failed"

        # A key's budget with fewer calls left than a turn may make stops the next turn.
        listed = _ok(client.get("/api/server-keys", headers=headers))
        used = at(listed, "keys", 0, "usage", "used_calls")
        assert isinstance(used, int)
        assert used >= 2
        _ok(
            client.put(
                f"/api/server-keys/keys/{key['key_id']}/budget",
                json={"budget_calls": used + MAXIMUM_TOOL_ROUNDS, "budget_tokens": None},
                headers=headers,
            )
        )
        _ok(
            client.post(
                f"/api/threads/{thread_id}/messages",
                json={"text": "Once more, please.", "client_message_id": "again"},
                headers=headers,
            ),
            201,
        )

        def second_result() -> object:
            found = _finished(client, headers, thread_id)
            return found[1] if len(found) > 1 else None

        refusal = _until(second_result)
        assert at(refusal, "outcome") == "failed"
        assert at(refusal, "provider_contact") == "none"
        assert at(refusal, "problem", "code") == "rate_limited"
        assert at(refusal, "problem", "details", "reason") == "server_budget_exhausted"

        # Once no project names a group of theirs, the host goes offline at the next sync;
        # its connector stays theirs.
        _name_server_key_groups(client, headers, world.project_id, [])
        _until(lambda: server_host() is None)

    mongo: pymongo.MongoClient[dict[str, object]]
    with pymongo.MongoClient(TEST_MONGO_URL) as mongo:
        database: Database[dict[str, object]] = mongo[settings.mongo.database_name]
        for name in database.list_collection_names():
            for document in database[name].find():
                # Ciphertext is the one place the key may be, sealed.
                document.pop("sealed", None)
                document.pop("device_key", None)
                capture.add(compact_json_text(document, default=str))
    seen = "\n".join(capture.texts)
    for observed in (
        '"tools/call"',
        '"turn.start"',
        '"turn.finished"',
        '"completion.tool_result"',
        "server_budget_exhausted",
        CANARY[-4:],
    ):
        assert observed in seen, observed
    assert capture.leaks() == []
