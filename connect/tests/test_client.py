"""Real loopback HTTP/WebSocket checks for the isolated runner client."""

from __future__ import annotations

import asyncio
import json
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
import httpx
import uvicorn
from dmw_connect.client import (
    ConnectionOptions,
    DeviceIdentity,
    PendingPairing,
    IncompatibleGatewayError,
    RevokedError,
    connect_once,
    await_confirmation,
    exchange_code,
    reconnect_delay,
    serve,
    server_origin,
    websocket_url,
)
from dmw_connect.dispatch import Dispatch
from fastapi import FastAPI, WebSocket, status
from fastapi.responses import RedirectResponse
from websockets.exceptions import ConnectionClosed, InvalidStatus


def test_connect_distribution_version_is_observed_or_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    from importlib.metadata import PackageNotFoundError
    from dmw_connect.client import _connect_version

    monkeypatch.setattr("dmw_connect.client.version", lambda name: "0.9.3")
    assert _connect_version() == "0.9.3"

    def missing(name: str) -> str:
        raise PackageNotFoundError(name)

    monkeypatch.setattr("dmw_connect.client.version", missing)
    assert _connect_version() is None


@pytest.mark.asyncio
@pytest.mark.parametrize("terminal", ["active", "revoked", "unexpected"])
async def test_pending_pairing_waits_for_exact_owner_activation_without_provider_work(monkeypatch, terminal):
    pending = PendingPairing("d" * 32, "private-credential" * 3, "private-proof" * 3,
                             datetime.now(UTC) + timedelta(minutes=5))
    statuses = iter(["pending_confirmation", terminal])
    requests = []

    def status_reply(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={"device_id": pending.device_id, "status": next(statuses)})

    real_client = httpx.AsyncClient
    monkeypatch.setattr("dmw_connect.client.httpx.AsyncClient", lambda **kwargs: real_client(
        transport=httpx.MockTransport(status_reply), **kwargs))

    async def no_wait(_seconds):
        pass

    monkeypatch.setattr("dmw_connect.client.asyncio.sleep", no_wait)
    with pytest.raises(ValueError, match="Owner confirmation"):
        await connect_once("https://example.org", pending)
    if terminal == "active":
        confirmed = await await_confirmation("https://example.org", pending)
        assert type(confirmed) is DeviceIdentity
        assert confirmed == DeviceIdentity(pending.device_id, pending.credential)
    else:
        with pytest.raises((RevokedError, ValueError)):
            await await_confirmation("https://example.org", pending)
    assert requests == [{"device_id": pending.device_id, "credential": pending.credential}] * 2
    assert pending.confirmation_challenge not in repr(requests)
    assert pending.credential not in repr(pending)
    assert pending.confirmation_challenge not in repr(pending)


@pytest.mark.asyncio
async def test_expired_pending_pairing_never_polls_or_connects(monkeypatch):
    pending = PendingPairing("d" * 32, "c" * 40, "p" * 32, datetime.now(UTC) - timedelta(seconds=1))
    with pytest.raises(ValueError, match="expired"):
        await await_confirmation("https://example.org", pending)


@pytest.fixture(autouse=True)
def no_provider_probe(monkeypatch: pytest.MonkeyPatch) -> None:
    class EmptyReporter:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        def current(self, now: float) -> list[dict[str, object]]:
            return []

        async def close(self) -> None:
            return None

    monkeypatch.setattr("dmw_connect.client.ProviderReporter", EmptyReporter)


@asynccontextmanager
async def gateway(app: FastAPI) -> AsyncIterator[str]:
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    listener.setblocking(False)
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="critical", access_log=False))
    task = asyncio.create_task(server.serve(sockets=[listener]))
    try:
        for _ in range(100):
            if server.started:
                break
            await asyncio.sleep(0.01)
        assert server.started
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        done, _ = await asyncio.wait({task}, timeout=5)
        assert task in done, "gateway shutdown timed out"
        task.result()


def test_origin_and_backoff_contract() -> None:
    assert (
        websocket_url("https://example.org") == "wss://example.org/api/runners/connect"
    )
    assert reconnect_delay(1) == 1
    assert reconnect_delay(20) == 30
    for value in (
        "http://example.org",
        "https://example.org/path",
        "https://user@example.org",
        "https://example.org?code=secret",
        "https://example.org#secret",
    ):
        with pytest.raises(ValueError):
            server_origin(value)


@pytest.mark.parametrize("present", [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (1, 0, 1), (0, 1, 1)])
def test_partial_gemini_connection_configuration_rejected(
    tmp_path: Path, present: tuple[int, int, int],
) -> None:
    with pytest.raises(ValueError):
        ConnectionOptions(
            gemini_home=tmp_path if present[0] else None,
            gemini_cli_bundle=tmp_path / "gemini.js" if present[1] else None,
            gemini_node_executable=tmp_path / "node.exe" if present[2] else None,
        )


@pytest.mark.asyncio
async def test_connection_uses_one_explicit_profile_for_probe_and_dispatch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    app = FastAPI()
    frames: list[dict[str, object]] = []
    probes = []
    invoked = []
    native = tmp_path / "codex.exe"
    gemini_home = tmp_path / "gemini"
    bundle, node = tmp_path / "bundle" / "gemini.js", tmp_path / "node.exe"
    expected = {"codex_home": tmp_path, "codex_native_executable": native,
                "gemini_home": gemini_home, "gemini_cli_bundle": bundle, "gemini_node_executable": node}

    class Reporter:
        def __init__(self, probe) -> None:
            probes.append(probe)

        def current(self, now: float) -> list[dict[str, object]]:
            return []

        async def close(self) -> None:
            pass

    async def observe(**kwargs):
        assert kwargs == expected
        return []

    async def execute(dispatch: Dispatch, **kwargs):
        assert kwargs == expected
        invoked.append(dispatch.request_id)
        return {"version": 1, "type": "failure", "request_id": dispatch.request_id,
                "error_code": "capability_blocked"}

    monkeypatch.setattr("dmw_connect.client.ProviderReporter", Reporter)
    monkeypatch.setattr("dmw_connect.client.probe_observations", observe)
    monkeypatch.setattr("dmw_connect.client.run_dispatch", execute)
    request_id = uuid4().hex

    @app.websocket("/api/runners/connect")
    async def ws_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        frames.append(await ws.receive_json())
        await ws.send_json({"version": 1, "type": "connected", "device_id": "device-one",
                            "heartbeat_interval_seconds": 60, "max_completion_frame_bytes": 1_000_000})
        frames.append(await ws.receive_json())
        await ws.send_json({"version": 1, "type": "heartbeat_ack"})
        await ws.send_json({"version": 1, "type": "complete", "request_id": request_id,
                            "expires_at": (datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
                            "request": {"schema_version": 1}})
        frames.append(await ws.receive_json())
        await ws.close(code=1008)

    async with gateway(app) as origin:
        with pytest.raises(ConnectionClosed):
            await asyncio.wait_for(connect_once(
                origin, DeviceIdentity("device-one", "b" * 40),
                options=ConnectionOptions(**expected),
            ), 5)
    assert invoked == [request_id]
    assert await probes[0]() == []
    assert str(tmp_path) not in json.dumps(frames)


@pytest.mark.asyncio
async def test_pairing_exchanges_code_in_body_without_following_redirect() -> None:
    app = FastAPI()
    leaked: list[str] = []
    expires_at = datetime.now(UTC) + timedelta(minutes=5)

    @app.post("/api/runners/pairings/exchange", status_code=status.HTTP_201_CREATED)
    async def exchange(body: dict[str, str]) -> dict[str, str]:
        assert body == {"code": "one-time-code", "label": "Laptop"}
        return {"device_id": "device-one", "credential": "a" * 40,
                "status": "pending_confirmation", "confirmation_challenge": "p" * 32,
                "confirmation_expires_at": expires_at.isoformat()}

    async with gateway(app) as origin:
        assert await exchange_code(origin, "one-time-code", "Laptop") == PendingPairing(
            "device-one",
            "a" * 40,
            "p" * 32, expires_at,
        )

    redirect_app = FastAPI()

    @redirect_app.post("/api/runners/pairings/exchange")
    async def redirect() -> RedirectResponse:
        return RedirectResponse("/leak", status_code=307)

    @redirect_app.post("/leak")
    async def leak(body: dict[str, str]) -> None:
        leaked.append(body["code"])

    async with gateway(redirect_app) as origin:
        with pytest.raises(ValueError, match="Pairing failed"):
            await exchange_code(origin, "one-time-code", "Laptop")
    assert leaked == []


@pytest.mark.asyncio
@pytest.mark.parametrize("connect_version", [None, "0.9.3"])
async def test_websocket_heartbeat_then_policy_close_is_reconnectable(
    monkeypatch: pytest.MonkeyPatch, connect_version: str | None,
) -> None:
    monkeypatch.setattr("dmw_connect.client._connect_version", lambda: connect_version)
    app = FastAPI()
    frames: list[dict[str, object]] = []

    @app.websocket("/api/runners/connect")
    async def ws_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        frames.append(await ws.receive_json())
        await ws.send_json(
            {
                "version": 1,
                "type": "connected",
                "device_id": "device-one",
                "heartbeat_interval_seconds": 60,
                "max_completion_frame_bytes": 1_000_000,
            }
        )
        frames.append(await ws.receive_json())
        await ws.send_json({"version": 1, "type": "heartbeat_ack"})
        await ws.close(code=1008)

    async with gateway(app) as origin:
        with pytest.raises(ConnectionClosed):
            await asyncio.wait_for(
                connect_once(
                    origin,
                    DeviceIdentity("device-one", "b" * 40),
                    options=ConnectionOptions(heartbeat_seconds=0.01),
                ),
                5,
            )
    assert frames == [
        {"version": 1, "type": "authenticate", "credential": "b" * 40},
        {"version": 1, "type": "heartbeat", "reported_providers": [],
         **({"connect_version": connect_version} if connect_version else {})},
    ]


@pytest.mark.asyncio
async def test_busy_session_reconnects_without_duplicate_execution() -> None:
    app = FastAPI()
    attempts = 0
    reconnected = asyncio.Event()

    @app.websocket("/api/runners/connect")
    async def ws_endpoint(ws: WebSocket) -> None:
        nonlocal attempts
        await ws.accept()
        await ws.receive_json()
        attempts += 1
        if attempts == 1:
            await ws.close(code=1013)
            return
        await ws.send_json(
            {
                "version": 1,
                "type": "connected",
                "device_id": "device-one",
                "heartbeat_interval_seconds": 10,
                "max_completion_frame_bytes": 1_000_000,
            }
        )
        heartbeat = await ws.receive_json()
        assert heartbeat["reported_providers"] == []
        await ws.send_json({"version": 1, "type": "heartbeat_ack"})
        reconnected.set()
        await asyncio.sleep(1)

    async with gateway(app) as origin:
        task = asyncio.create_task(
            serve(
                origin,
                DeviceIdentity("device-one", "c" * 40),
                options=ConnectionOptions(
                    heartbeat_seconds=0.01, maximum_reconnect_seconds=0.01
                ),
            )
        )
        try:
            await asyncio.wait_for(reconnected.wait(), 3)
            assert attempts == 2
        finally:
            task.cancel()
            done, _ = await asyncio.wait({task}, timeout=5)
            assert task in done, "client cancellation timed out"
            with pytest.raises(asyncio.CancelledError):
                task.result()


@pytest.mark.asyncio
async def test_invalid_http_handshake_retries_then_preauth_rejection_stops(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = FastAPI()
    successful_connections = 0
    credential = "private-device-credential-" + "x" * 20

    @app.websocket("/api/runners/connect")
    async def ws_endpoint(ws: WebSocket) -> None:
        nonlocal successful_connections
        successful_connections += 1
        await ws.accept()
        assert (await ws.receive_json())["credential"] == credential
        if successful_connections == 2:
            await ws.close(code=1008)
            return
        await ws.send_json(
            {
                "version": 1,
                "type": "connected",
                "device_id": "device-one",
                "heartbeat_interval_seconds": 10,
                "max_completion_frame_bytes": 1_000_000,
            }
        )
        assert (await ws.receive_json())["type"] == "heartbeat"
        await ws.send_json({"version": 1, "type": "heartbeat_ack"})
        await ws.close(code=1008)

    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    listener.setblocking(False)
    origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
    server = uvicorn.Server(uvicorn.Config(app, log_level="critical", access_log=False))
    bad_handshakes = 0

    async def first_bad_then_gateway() -> None:
        nonlocal bad_handshakes
        connection, _ = await asyncio.get_running_loop().sock_accept(listener)
        try:
            bad_handshakes += 1
            await asyncio.get_running_loop().sock_sendall(
                connection, b"NOT HTTP\r\n\r\n"
            )
        finally:
            connection.close()
        await server.serve(sockets=[listener])

    server_task = asyncio.create_task(first_bad_then_gateway())
    try:
        with pytest.raises(RevokedError):
            await asyncio.wait_for(
                serve(
                    origin,
                    DeviceIdentity("device-one", credential),
                    options=ConnectionOptions(maximum_reconnect_seconds=0.01),
                ),
                timeout=5,
            )
    finally:
        server.should_exit = True
        done, _ = await asyncio.wait({server_task}, timeout=5)
        assert server_task in done, "gateway shutdown timed out"
        server_task.result()
    assert bad_handshakes == 1
    assert successful_connections == 2
    assert "InvalidMessage" in caplog.text
    assert credential not in caplog.text


@pytest.mark.asyncio
async def test_websocket_redirect_does_not_receive_device_credential() -> None:
    app = FastAPI()
    redirected = asyncio.Event()

    @app.websocket("/api/runners/connect")
    async def redirect(ws: WebSocket) -> None:
        response = RedirectResponse("/redirected", status_code=307)
        # Uvicorn supplies the denial body length; avoid a duplicate wire header.
        del response.headers["content-length"]
        await ws.send_denial_response(response)

    @app.websocket("/redirected")
    async def destination(ws: WebSocket) -> None:
        await ws.accept()
        redirected.set()

    async with gateway(app) as origin:
        with pytest.raises(InvalidStatus) as rejected:
            await asyncio.wait_for(
                connect_once(origin, DeviceIdentity("device-one", "d" * 40)),
                5,
            )
    assert rejected.value.response.status_code == 307
    assert not redirected.is_set()


@pytest.mark.asyncio
async def test_one_completion_result_is_acknowledged_on_real_socket() -> None:
    app = FastAPI()
    request_id = uuid4().hex
    results: list[dict[str, object]] = []
    executed: list[str] = []

    async def executor(dispatch: Dispatch) -> dict[str, object]:
        executed.append(dispatch.request_id)
        return {
            "version": 1,
            "type": "result",
            "request_id": dispatch.request_id,
            "response": {
                "schema_version": 1,
                "message": {"role": "assistant", "content": "ok"},
            },
        }

    @app.websocket("/api/runners/connect")
    async def ws_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        await ws.receive_json()
        await ws.send_json(
            {
                "version": 1,
                "type": "connected",
                "device_id": "device-one",
                "heartbeat_interval_seconds": 10,
                "max_completion_frame_bytes": 1_000_000,
            }
        )
        assert (await ws.receive_json())["type"] == "heartbeat"
        await ws.send_json({"version": 1, "type": "heartbeat_ack"})
        await ws.send_json(
            {
                "version": 1,
                "type": "complete",
                "request_id": request_id,
                "expires_at": (datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
                "request": {"schema_version": 1},
            }
        )
        results.append(await ws.receive_json())
        await ws.send_json(
            {
                "version": 1,
                "type": "result_ack",
                "request_id": request_id,
                "accepted": True,
                "duplicate": False,
            }
        )
        await ws.close(code=1008)

    async with gateway(app) as origin:
        with pytest.raises(ConnectionClosed):
            await asyncio.wait_for(
                connect_once(
                    origin,
                    DeviceIdentity("device-one", "e" * 40),
                    executor=executor,
                ),
                5,
            )
    assert executed == [request_id]
    assert results[0]["type"] == "result"
    assert results[0]["request_id"] == request_id


@pytest.mark.asyncio
async def test_cancel_stops_inflight_completion_without_result() -> None:
    app = FastAPI()
    request_id = uuid4().hex
    cancelled = asyncio.Event()

    async def executor(dispatch: Dispatch) -> dict[str, object]:
        try:
            await asyncio.Future()
        except asyncio.CancelledError:
            cancelled.set()
            raise
        raise AssertionError("unreachable")

    @app.websocket("/api/runners/connect")
    async def ws_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        await ws.receive_json()
        await ws.send_json(
            {
                "version": 1,
                "type": "connected",
                "device_id": "device-one",
                "heartbeat_interval_seconds": 10,
                "max_completion_frame_bytes": 1_000_000,
            }
        )
        await ws.receive_json()
        await ws.send_json({"version": 1, "type": "heartbeat_ack"})
        await ws.send_json(
            {
                "version": 1,
                "type": "complete",
                "request_id": request_id,
                "expires_at": (datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
                "request": {"schema_version": 1},
            }
        )
        await asyncio.sleep(0.05)
        await ws.send_json({"version": 1, "type": "cancel", "request_id": request_id})
        await asyncio.sleep(0.05)
        await ws.close(code=1008)

    async with gateway(app) as origin:
        with pytest.raises(ConnectionClosed):
            await asyncio.wait_for(
                connect_once(
                    origin,
                    DeviceIdentity("device-one", "f" * 40),
                    executor=executor,
                ),
                5,
            )
    assert cancelled.is_set()


@pytest.mark.asyncio
async def test_advertised_budget_above_local_limit_stops_before_heartbeat() -> None:
    app = FastAPI()

    @app.websocket("/api/runners/connect")
    async def ws_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        await ws.receive_json()
        await ws.send_json(
            {
                "version": 1,
                "type": "connected",
                "device_id": "device-one",
                "heartbeat_interval_seconds": 60,
                "max_completion_frame_bytes": 2_000_000,
            }
        )
        await asyncio.sleep(0.05)

    async with gateway(app) as origin:
        with pytest.raises(IncompatibleGatewayError, match="frame budget"):
            await asyncio.wait_for(
                connect_once(origin, DeviceIdentity("device-one", "g" * 40)),
                5,
            )


@pytest.mark.asyncio
async def test_large_provider_catalog_reports_unknown_within_gateway_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class LargeReporter:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        def current(self, now: float) -> list[dict[str, object]]:
            return [
                {
                    "provider": "anthropic",
                    "models": [
                        {"id": "model-" + str(index), "label": "x" * 160}
                        for index in range(100)
                    ],
                }
            ]

        async def close(self) -> None:
            return None

    monkeypatch.setattr("dmw_connect.client.ProviderReporter", LargeReporter)
    app = FastAPI()
    reports: list[dict[str, object]] = []

    @app.websocket("/api/runners/connect")
    async def ws_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        await ws.receive_json()
        await ws.send_json(
            {
                "version": 1,
                "type": "connected",
                "device_id": "device-one",
                "heartbeat_interval_seconds": 10,
                "max_completion_frame_bytes": 4096,
            }
        )
        reports.append(await ws.receive_json())
        await ws.send_json({"version": 1, "type": "heartbeat_ack"})
        await ws.close(code=1008)

    async with gateway(app) as origin:
        with pytest.raises(ConnectionClosed):
            await asyncio.wait_for(
                connect_once(origin, DeviceIdentity("device-one", "i" * 40)),
                5,
            )
    assert reports[0]["reported_providers"] == []


@pytest.mark.asyncio
async def test_disconnect_cancels_inflight_and_reconnect_does_not_replay() -> None:
    app = FastAPI()
    request_id = uuid4().hex
    attempts = 0
    started = asyncio.Event()
    cancelled = asyncio.Event()
    reconnected = asyncio.Event()
    execution_count = 0

    async def executor(dispatch: Dispatch) -> dict[str, object]:
        nonlocal execution_count
        execution_count += 1
        started.set()
        try:
            await asyncio.Future()
        except asyncio.CancelledError:
            cancelled.set()
            raise
        raise AssertionError("unreachable")

    @app.websocket("/api/runners/connect")
    async def ws_endpoint(ws: WebSocket) -> None:
        nonlocal attempts
        attempts += 1
        await ws.accept()
        await ws.receive_json()
        await ws.send_json(
            {
                "version": 1,
                "type": "connected",
                "device_id": "device-one",
                "heartbeat_interval_seconds": 60,
                "max_completion_frame_bytes": 1_000_000,
            }
        )
        await ws.receive_json()
        await ws.send_json({"version": 1, "type": "heartbeat_ack"})
        if attempts == 1:
            await ws.send_json(
                {
                    "version": 1,
                    "type": "complete",
                    "request_id": request_id,
                    "expires_at": (
                        datetime.now(UTC) + timedelta(seconds=30)
                    ).isoformat(),
                    "request": {"schema_version": 1},
                }
            )
            await asyncio.wait_for(started.wait(), 1)
            await ws.close(code=1008)
        else:
            reconnected.set()
            await asyncio.sleep(1)

    async with gateway(app) as origin:
        task = asyncio.create_task(
            serve(
                origin,
                DeviceIdentity("device-one", "h" * 40),
                options=ConnectionOptions(maximum_reconnect_seconds=0.01),
                executor=executor,
            )
        )
        try:
            await asyncio.wait_for(reconnected.wait(), 3)
            assert cancelled.is_set()
            assert execution_count == 1
            assert attempts == 2
        finally:
            task.cancel()
            done, _ = await asyncio.wait({task}, timeout=5)
            assert task in done, "client cancellation timed out"
            with pytest.raises(asyncio.CancelledError):
                task.result()
