"""Outbound-only pairing and status transport for a personal runner."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import time
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidMessage, InvalidStatus

from .dispatch import Dispatch, failure, parse_dispatch, run_dispatch
from .providers import ProfileOptions, ProviderReporter, probe_observations, validate_gemini_profile_paths

_LOG = logging.getLogger("dmw_connect")


def _connect_version() -> str | None:
    """Report the installed distribution; an unpackaged checkout stays unknown."""
    try:
        return version("dmw-connect")
    except PackageNotFoundError:
        return None


@dataclass(frozen=True)
class DeviceIdentity:
    device_id: str
    credential: str = field(repr=False)


@dataclass(frozen=True)
class PendingPairing(DeviceIdentity):
    confirmation_challenge: str = field(repr=False)
    confirmation_expires_at: datetime


@dataclass(frozen=True)
class ConnectionEvent:
    state: Literal["connecting", "retrying", "rejected", "incompatible", "stopped"]
    failures: int = 0
    retry_after_seconds: float | None = None


@dataclass(frozen=True)
class ConnectionOptions:
    heartbeat_seconds: float = 10
    handshake_timeout: float = 5
    acknowledgement_timeout: float = 5
    maximum_reconnect_seconds: float = 30
    maximum_frame_bytes: int = 1_000_000
    codex_home: Path | None = None
    codex_native_executable: Path | None = None
    gemini_home: Path | None = None
    gemini_cli_bundle: Path | None = None
    gemini_node_executable: Path | None = None

    def __post_init__(self) -> None:
        intervals = (
            self.heartbeat_seconds, self.handshake_timeout,
            self.acknowledgement_timeout, self.maximum_reconnect_seconds,
        )
        if any(type(value) not in {int, float} or not math.isfinite(value) or value <= 0 for value in intervals):
            raise ValueError("Connection intervals must be positive and finite")
        if type(self.maximum_frame_bytes) is not int or self.maximum_frame_bytes < 4096:
            raise ValueError("Maximum frame budget must be at least 4096 bytes")
        if self.codex_native_executable is not None and self.codex_home is None:
            raise ValueError("A Codex executable requires a dedicated Codex home")
        validate_gemini_profile_paths(
            self.gemini_home, self.gemini_cli_bundle, self.gemini_node_executable,
        )

    def provider_options(self) -> ProfileOptions:
        """Pass the same explicitly selected profiles to probe and dispatch."""
        return {
            "codex_home": self.codex_home,
            "codex_native_executable": self.codex_native_executable,
            "gemini_home": self.gemini_home,
            "gemini_cli_bundle": self.gemini_cli_bundle,
            "gemini_node_executable": self.gemini_node_executable,
        }


class RevokedError(Exception):
    """The gateway rejected this device credential or revoked the device."""


class IncompatibleGatewayError(ValueError):
    """The deployment's frame budget exceeds this client's configured budget."""


def _consume_receive_result(task: asyncio.Task[Any]) -> None:
    """Observe a receive that finishes after its WebSocket starts closing."""
    if not task.cancelled():
        task.exception()


class _NoRedirectConnect(connect):
    """Keep the socket on the exact paired origin and endpoint."""

    def process_redirect(self, exc: Exception) -> Exception | str:
        return exc


def server_origin(value: str) -> str:
    """Accept an exact HTTPS origin, with HTTP limited to literal loopback hosts."""
    parts = urlsplit(value)
    loopback = parts.hostname in {"localhost", "127.0.0.1", "::1"}
    if (
        parts.scheme != "https"
        and not (parts.scheme == "http" and loopback)
        or not parts.hostname
        or parts.username
        or parts.password
        or parts.path not in {"", "/"}
        or parts.query
        or parts.fragment
    ):
        raise ValueError(
            "Server must be an HTTPS origin (HTTP is allowed on loopback only)"
        )
    try:
        port = parts.port
    except ValueError as error:
        raise ValueError("Invalid server port") from error
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Invalid server port")
    # A literal IPv6 host must retain its brackets in the authority.
    return f"{parts.scheme}://{parts.netloc}".rstrip("/")


def websocket_url(origin: str) -> str:
    validated = server_origin(origin)
    scheme = "wss" if validated.startswith("https://") else "ws"
    return scheme + validated[validated.index("://") :] + "/api/runners/connect"


def reconnect_delay(failures: int, *, maximum: float = 30) -> float:
    """Bound reconnects without multiplying retries in provider execution."""
    return min(maximum, float(2 ** min(max(failures - 1, 0), 5)))


async def exchange_code(origin: str, code: str, label: str) -> PendingPairing:
    base = server_origin(origin)
    if not code or not label or len(label) > 120:
        raise ValueError("A pairing code and device label are required")
    # No redirects: a malicious 3xx target must never receive the pairing code.
    async with httpx.AsyncClient(
        follow_redirects=False, trust_env=False, timeout=10
    ) as client:
        response = await client.post(
            base + "/api/runners/pairings/exchange", json={"code": code, "label": label}
        )
    if response.status_code != 201:
        raise ValueError("Pairing failed or expired; create a new code on the website")
    payload = response.json()
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("device_id"), str)
        or not isinstance(payload.get("credential"), str)
        or len(payload["credential"]) < 30
        or payload.get("status") != "pending_confirmation"
        or not isinstance(payload.get("confirmation_challenge"), str)
        or len(payload["confirmation_challenge"]) < 30
        or not isinstance(payload.get("confirmation_expires_at"), str)
    ):
        raise ValueError("Gateway returned an invalid pairing response")
    try:
        expires_at = datetime.fromisoformat(payload["confirmation_expires_at"])
    except ValueError:
        raise ValueError("Gateway returned an invalid pairing response") from None
    if expires_at.tzinfo is None or expires_at <= datetime.now(UTC):
        raise ValueError("Pairing confirmation expired; create a new code on the website")
    return PendingPairing(payload["device_id"], payload["credential"],
                          payload["confirmation_challenge"], expires_at)


async def await_confirmation(origin: str, pending: PendingPairing) -> DeviceIdentity:
    """Observe only this credential until its owner authorizes the exact device."""
    base = server_origin(origin)
    async with httpx.AsyncClient(follow_redirects=False, trust_env=False, timeout=10) as client:
        while datetime.now(UTC) < pending.confirmation_expires_at:
            response = await client.post(base + "/api/runners/pairings/status", json={
                "device_id": pending.device_id, "credential": pending.credential,
            })
            if response.status_code != 200:
                raise ValueError("Pairing confirmation unavailable; renew pairing on the website")
            payload = response.json()
            if not isinstance(payload, dict) or payload.get("device_id") != pending.device_id:
                raise ValueError("Gateway returned an invalid pairing status")
            if payload.get("status") == "active":
                return DeviceIdentity(pending.device_id, pending.credential)
            if payload.get("status") == "revoked":
                raise RevokedError("Pairing cancelled or expired; renew pairing on the website")
            if payload.get("status") != "pending_confirmation":
                raise ValueError("Gateway returned an invalid pairing status")
            await asyncio.sleep(min(1, max(0, (pending.confirmation_expires_at - datetime.now(UTC)).total_seconds())))
    raise ValueError("Pairing confirmation expired; create a new code on the website")


async def connect_once(
    origin: str,
    identity: DeviceIdentity,
    *,
    options: ConnectionOptions | None = None,
    executor: Callable[[Dispatch], Awaitable[dict[str, Any]]] | None = None,
) -> None:
    """Authenticate, report only verified capabilities, and wait for revocation."""
    if isinstance(identity, PendingPairing):
        raise ValueError("Owner confirmation is required before connecting")
    options = options or ConnectionOptions()
    executor = executor or partial(run_dispatch, **options.provider_options())
    reporter = ProviderReporter(partial(probe_observations, **options.provider_options()))
    authenticated = False
    connect_version = _connect_version()
    try:
        async with _NoRedirectConnect(
            websocket_url(origin),
            proxy=None,
            open_timeout=options.handshake_timeout,
            ping_interval=20,
            ping_timeout=20,
            close_timeout=1,
            max_size=options.maximum_frame_bytes,
        ) as ws:
            await ws.send(
                json.dumps(
                    {
                        "version": 1,
                        "type": "authenticate",
                        "credential": identity.credential,
                    }
                )
            )
            connected = json.loads(
                await asyncio.wait_for(
                    ws.recv(),
                    timeout=options.handshake_timeout,
                )
            )
            if not isinstance(connected, dict):
                raise TypeError("Invalid gateway authentication response")
            if (
                connected.get("version"),
                connected.get("type"),
                connected.get("device_id"),
            ) != (
                1,
                "connected",
                identity.device_id,
            ):
                raise ValueError("Unexpected gateway authentication response")
            server_interval = connected.get("heartbeat_interval_seconds")
            if (
                not isinstance(server_interval, (int, float))
                or isinstance(server_interval, bool)
                or not math.isfinite(server_interval)
                or server_interval <= 0
            ):
                raise ValueError("Invalid gateway heartbeat interval")
            frame_limit = connected.get("max_completion_frame_bytes")
            if type(frame_limit) is not int or frame_limit <= 0:
                raise ValueError("Invalid gateway completion frame limit")
            if frame_limit > options.maximum_frame_bytes:
                raise IncompatibleGatewayError(
                    "Gateway completion frame budget exceeds this client's configured limit"
                )
            authenticated = True
            _LOG.info("Connected to DMW gateway")
            heartbeat_seconds = min(options.heartbeat_seconds, server_interval)
            loop = asyncio.get_running_loop()
            active: asyncio.Task[None] | None = None
            active_id: str | None = None

            async def complete_and_send(dispatch: Dispatch) -> None:
                try:
                    terminal = await executor(dispatch)
                except asyncio.CancelledError:
                    raise
                except Exception:  # noqa: BLE001 - never relay exception text
                    terminal = failure(dispatch.request_id, "outcome_unknown")
                encoded = json.dumps(terminal, allow_nan=False)
                if len(encoded.encode("utf-8")) > frame_limit:
                    encoded = json.dumps(
                        failure(dispatch.request_id, "outcome_unknown")
                    )
                await ws.send(encoded)

            async def send_heartbeat() -> None:
                payload = {
                    "version": 1,
                    "type": "heartbeat",
                    "reported_providers": reporter.current(time.monotonic()),
                }
                if connect_version is not None:
                    payload["connect_version"] = connect_version
                try:
                    encoded = json.dumps(payload, allow_nan=False)
                except (TypeError, ValueError):
                    encoded = ""
                if not encoded or len(encoded.encode("utf-8")) > frame_limit:
                    _LOG.warning(
                        "Provider observations exceed gateway frame budget; reporting unknown"
                    )
                    encoded = json.dumps({**payload, "reported_providers": []})
                if len(encoded.encode("utf-8")) > frame_limit:
                    raise IncompatibleGatewayError(
                        "Gateway frame budget cannot fit a heartbeat"
                    )
                await ws.send(encoded)

            try:
                await send_heartbeat()
                next_heartbeat = loop.time() + heartbeat_seconds
                ack_deadline: float | None = (
                    loop.time() + options.acknowledgement_timeout
                )
                while True:
                    now = loop.time()
                    deadline = min(next_heartbeat, ack_deadline or float("inf"))
                    receive = asyncio.create_task(ws.recv())
                    waiting: set[asyncio.Task[Any]] = {receive}
                    if active is not None and not active.done():
                        waiting.add(active)
                    try:
                        done, _ = await asyncio.wait(
                            waiting,
                            timeout=max(0.001, deadline - now),
                            return_when=asyncio.FIRST_COMPLETED,
                        )
                        if active is not None and active in done:
                            await active
                    finally:
                        if not receive.done():
                            receive.cancel()
                            current = asyncio.current_task()
                            if current is not None and current.cancelling():
                                # Let the WebSocket context close before recv settles.
                                receive.add_done_callback(_consume_receive_result)
                            else:
                                with suppress(asyncio.CancelledError, ConnectionClosed):
                                    await receive
                    if receive not in done:
                        now = loop.time()
                        if ack_deadline is not None and now >= ack_deadline:
                            raise TimeoutError("Gateway heartbeat was not acknowledged")
                        if now >= next_heartbeat:
                            await send_heartbeat()
                            next_heartbeat = now + heartbeat_seconds
                            ack_deadline = now + options.acknowledgement_timeout
                        continue
                    raw = receive.result()
                    if (
                        len(raw.encode("utf-8") if isinstance(raw, str) else raw)
                        > frame_limit
                    ):
                        raise ValueError("Oversized gateway frame")
                    frame = json.loads(raw)
                    if not isinstance(frame, dict) or frame.get("version") != 1:
                        raise ValueError("Invalid gateway frame")
                    kind = frame.get("type")
                    if kind == "heartbeat_ack":
                        ack_deadline = None
                    elif kind == "complete":
                        if active is not None:
                            raise ValueError("Concurrent completion is unsupported")
                        dispatch = parse_dispatch(frame)
                        active_id = dispatch.request_id
                        active = asyncio.create_task(complete_and_send(dispatch))
                    elif kind == "cancel":
                        if frame.get("request_id") == active_id and active is not None:
                            active.cancel()
                            with suppress(asyncio.CancelledError, ConnectionClosed):
                                await active
                            active = None
                            active_id = None
                    elif kind == "result_ack":
                        if frame.get("request_id") == active_id and active is not None:
                            if not active.done():
                                raise ValueError("Premature completion acknowledgement")
                            await active
                            active = None
                            active_id = None
                    else:
                        raise ValueError("Unsupported gateway frame")
            finally:
                if active is not None:
                    active.cancel()
                    with suppress(asyncio.CancelledError, ConnectionClosed):
                        await active
    except ConnectionClosed as error:
        if not authenticated and error.rcvd is not None and error.rcvd.code == 1008:
            raise RevokedError("Runner device was rejected or revoked") from None
        raise
    except InvalidStatus as error:
        if error.response.status_code in {401, 403}:
            raise RevokedError("Runner device was rejected or revoked") from None
        raise
    finally:
        await reporter.close()


async def serve(
    origin: str,
    identity: DeviceIdentity,
    *,
    options: ConnectionOptions | None = None,
    executor: Callable[[Dispatch], Awaitable[dict[str, Any]]] | None = None,
    observe: Callable[[ConnectionEvent], None] | None = None,
) -> None:
    """Reconnect on transport loss; policy rejection requires a fresh pairing."""
    options = options or ConnectionOptions()
    server_origin(origin)
    failures = 0
    while True:
        try:
            if observe is not None:
                observe(ConnectionEvent("connecting", failures))
            await connect_once(origin, identity, options=options, executor=executor)
            failures = 0
        except RevokedError:
            if observe is not None:
                observe(ConnectionEvent("rejected", failures))
            _LOG.error("Device credential rejected or revoked; stopping")
            raise
        except IncompatibleGatewayError:
            if observe is not None:
                observe(ConnectionEvent("incompatible", failures))
            _LOG.error("Gateway frame budget exceeds local limit; stopping")
            raise
        except asyncio.CancelledError:
            if observe is not None:
                observe(ConnectionEvent("stopped", failures))
            raise
        except (
            OSError,
            TimeoutError,
            ConnectionClosed,
            InvalidMessage,
            InvalidStatus,
            ValueError,
            TypeError,
        ) as error:
            current = asyncio.current_task()
            if current is not None and current.cancelling():
                raise asyncio.CancelledError from None
            failures += 1
            delay = reconnect_delay(
                failures,
                maximum=options.maximum_reconnect_seconds,
            )
            if observe is not None:
                observe(ConnectionEvent("retrying", failures, delay))
            _LOG.warning(
                "Gateway connection lost (%s); retrying in %.1f seconds",
                type(error).__name__,
                delay,
            )
            try:
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                if observe is not None:
                    observe(ConnectionEvent("stopped", failures))
                raise
