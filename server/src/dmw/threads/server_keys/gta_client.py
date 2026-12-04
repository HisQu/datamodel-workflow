"""The server's GTA: `gta serve --stdio` as a sidecar, started on demand (PR-1, ADR-0020).

The same versioned contract the connector speaks: JSON-RPC 2.0, one message per line. The
sidecar starts on the first call and stops after `idle_stop_seconds` without one, so it
holds no memory while server keys are unused (C-2). Keys go to it per call
(`credentials`), never in `initialize`, so a restarted sidecar needs no state. Its stderr
is discarded: GTA logs nothing, and a provider's text must not reach the server's log.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text, jcs_text
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

    from pydantic import JsonValue

_logger: Final = logging.getLogger(__name__)

CONTRACT_VERSION: Final = "1.2.0"
"""The contract this server speaks; `completion.tool_loop` arrived in 1.2.0."""
PROVIDER_ENVIRONMENT: Final = (
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "GOOGLE_API_KEY",
    "GEMINI_API_KEY",
    "KISSKI_API_KEY",
)
"""Never handed to GTA: it gets keys per call only."""
_MAXIMUM_LINE_BYTES: Final = 64 * 1024 * 1024
_EXIT_GRACE_SECONDS: Final = 5.0

type Notification = Callable[[str, dict[str, JsonValue]], None]
"""Told the method and params of each notification about a request."""


class GatewayState(StrEnum):
    STOPPED = "stopped"
    STARTING = "starting"
    READY = "ready"
    STOPPING = "stopping"


class GatewayEvent(StrEnum):
    START = "start"
    STARTED = "started"
    START_FAILED = "start_failed"
    STOP = "stop"
    EXITED = "exited"


GATEWAY_STATE_MACHINE: Final = StateMachine(
    name="server GTA",
    transitions=[
        Transition(GatewayState.STOPPED, GatewayEvent.START, GatewayState.STARTING),
        Transition(GatewayState.STARTING, GatewayEvent.STARTED, GatewayState.READY),
        Transition(GatewayState.STARTING, GatewayEvent.START_FAILED, GatewayState.STOPPED),
        Transition(GatewayState.READY, GatewayEvent.STOP, GatewayState.STOPPING),
        Transition(GatewayState.READY, GatewayEvent.EXITED, GatewayState.STOPPED),
        Transition(GatewayState.STOPPING, GatewayEvent.EXITED, GatewayState.STOPPED),
    ],
)


@dataclass(frozen=True, slots=True)
class GtaRoute:
    """A route as GTA's `initialize` takes it: never a key."""

    route_id: str
    provider: str
    base_url: str | None
    key_fingerprint: str


class GtaCallError(Exception):
    """GTA answered a request with a JSON-RPC error; `gta_code` is GTA's stable code."""

    def __init__(self, code: int, gta_code: str, data: dict[str, JsonValue]) -> None:
        super().__init__(f"GTA error {code} ({gta_code})")
        self.code = code
        self.gta_code = gta_code
        self.data = data


@dataclass(slots=True)
class _Running:
    process: asyncio.subprocess.Process
    reader: asyncio.Task[None]
    pending: dict[int, asyncio.Future[dict[str, JsonValue]]]
    listeners: dict[int, Notification]
    routes_signature: str


@final
class GtaGateway:
    __slots__ = (
        "_cache_directory",
        "_command",
        "_idle_stop_seconds",
        "_idle_timer",
        "_in_flight",
        "_lock",
        "_next_id",
        "_routes",
        "_running",
        "_start_timeout_seconds",
        "_state",
    )

    def __init__(
        self,
        command: Sequence[str],
        *,
        cache_directory: Path,
        routes: Callable[[], list[GtaRoute]],
        idle_stop_seconds: float,
        start_timeout_seconds: float = 60,
    ) -> None:
        self._command = tuple(command)
        self._cache_directory = cache_directory
        self._routes = routes
        self._idle_stop_seconds = idle_stop_seconds
        self._start_timeout_seconds = start_timeout_seconds
        self._state = GatewayState.STOPPED
        self._running: _Running | None = None
        self._lock = asyncio.Lock()
        self._next_id = 0
        self._in_flight = 0
        self._idle_timer: asyncio.TimerHandle | None = None

    @property
    def state(self) -> GatewayState:
        return self._state

    @property
    def process_id(self) -> int | None:
        """The running sidecar's process, for diagnostics and memory measurement."""
        return self._running.process.pid if self._running is not None else None

    async def call(
        self,
        method: str,
        params: dict[str, JsonValue],
        *,
        on_notification: Notification | None = None,
        on_sent: Callable[[], None] | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, JsonValue]:
        """One request; starts the sidecar if needed. `on_sent` runs once the request is
        written, before it is drained: from then on GTA may reach the provider. A request
        that times out or is cancelled is cancelled in GTA too, so its loop stops spending. Raises
        `GtaCallError` for GTA's errors and `DmwError(DEPENDENCY_UNAVAILABLE)` when GTA
        cannot run."""
        self._in_flight += 1
        if self._idle_timer is not None:
            self._idle_timer.cancel()
            self._idle_timer = None
        try:
            running = await self._ensure_running()
            request_id = self._new_id()
            future: asyncio.Future[dict[str, JsonValue]] = (
                asyncio.get_running_loop().create_future()
            )
            running.pending[request_id] = future
            if on_notification is not None:
                running.listeners[request_id] = on_notification
            try:
                await self._write(
                    running,
                    {"id": request_id, "method": method, "params": params},
                    written=on_sent,
                )
                return await asyncio.wait_for(future, timeout=timeout_seconds)
            except (asyncio.CancelledError, TimeoutError):
                with contextlib.suppress(DmwError, OSError):
                    await self._write(
                        running,
                        {"method": "completion.cancel", "params": {"request_id": request_id}},
                    )
                raise
            finally:
                running.pending.pop(request_id, None)
                running.listeners.pop(request_id, None)
        finally:
            self._in_flight -= 1
            if self._in_flight == 0 and self._running is not None:
                self._idle_timer = asyncio.get_running_loop().call_later(
                    self._idle_stop_seconds, lambda: asyncio.ensure_future(self._stop_if_idle())
                )

    async def close(self) -> None:
        if self._idle_timer is not None:
            self._idle_timer.cancel()
        async with self._lock:
            await self._stop()

    # ------------------------------------------------------------ lifecycle

    async def _ensure_running(self) -> _Running:
        async with self._lock:
            routes = self._routes()
            signature = jcs_text([_route_params(route) for route in routes])
            if self._running is not None and self._running.process.returncode is None:
                if self._running.routes_signature != signature:
                    await self._initialize(self._running, routes)
                    self._running.routes_signature = signature
                return self._running
            if self._running is not None:
                self._state = GATEWAY_STATE_MACHINE.apply(self._state, GatewayEvent.EXITED)
                self._running = None
            self._state = GATEWAY_STATE_MACHINE.apply(self._state, GatewayEvent.START)
            started: _Running | None = None
            try:
                started = await self._start(signature)
                await self._initialize(started, routes)
            except (OSError, DmwError, GtaCallError, TimeoutError) as error:
                self._state = GATEWAY_STATE_MACHINE.apply(self._state, GatewayEvent.START_FAILED)
                self._running = None
                if started is not None:
                    await self._kill(started)
                raise DmwError(
                    ErrorCode.DEPENDENCY_UNAVAILABLE,
                    "The server's GTA could not be started.",
                    details={"setting": "threads.server_keys.gta_command"},
                ) from error
            self._state = GATEWAY_STATE_MACHINE.apply(self._state, GatewayEvent.STARTED)
            return started

    async def _start(self, signature: str) -> _Running:
        environment = {
            name: value for name, value in os.environ.items() if name not in PROVIDER_ENVIRONMENT
        }
        self._cache_directory.mkdir(parents=True, exist_ok=True)
        process = await asyncio.create_subprocess_exec(
            *self._command,
            "serve",
            "--stdio",
            "--cache-dir",
            str(self._cache_directory),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env=environment,
            limit=_MAXIMUM_LINE_BYTES,
        )
        running = _Running(
            process=process,
            reader=asyncio.create_task(asyncio.sleep(0)),
            pending={},
            listeners={},
            routes_signature=signature,
        )
        running.reader = asyncio.create_task(self._read(running))
        self._running = running
        return running

    async def _initialize(self, running: _Running, routes: list[GtaRoute]) -> None:
        request_id = self._new_id()
        future: asyncio.Future[dict[str, JsonValue]] = asyncio.get_running_loop().create_future()
        running.pending[request_id] = future
        await self._write(
            running,
            {
                "id": request_id,
                "method": "initialize",
                "params": {
                    "contract_version": CONTRACT_VERSION,
                    "client": {"name": "dmw-server"},
                    "routes": [_route_params(route) for route in routes],
                },
            },
        )
        try:
            await asyncio.wait_for(future, timeout=self._start_timeout_seconds)
        finally:
            running.pending.pop(request_id, None)

    async def _stop_if_idle(self) -> None:
        async with self._lock:
            if self._in_flight == 0:
                await self._stop()

    async def _stop(self) -> None:
        running, self._running = self._running, None
        if running is None:
            return
        if self._state is GatewayState.READY:
            self._state = GATEWAY_STATE_MACHINE.apply(self._state, GatewayEvent.STOP)
        with contextlib.suppress(OSError, DmwError):
            await self._write(running, {"id": self._new_id(), "method": "shutdown", "params": {}})
        try:
            await asyncio.wait_for(running.process.wait(), timeout=_EXIT_GRACE_SECONDS)
        except TimeoutError:
            await self._kill(running)
        running.reader.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await running.reader
        if self._state is not GatewayState.STOPPED:
            self._state = GATEWAY_STATE_MACHINE.apply(self._state, GatewayEvent.EXITED)

    @staticmethod
    async def _kill(running: _Running) -> None:
        if running.process.returncode is None:
            running.process.kill()
            await running.process.wait()

    # ------------------------------------------------------------ framing

    def _new_id(self) -> int:
        self._next_id += 1
        return self._next_id

    @staticmethod
    async def _write(
        running: _Running,
        message: dict[str, JsonValue],
        *,
        written: Callable[[], None] | None = None,
    ) -> None:
        stdin = running.process.stdin
        if stdin is None or running.process.returncode is not None:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The server's GTA is not running.")
        try:
            stdin.write(compact_json_text({"jsonrpc": "2.0", **message}).encode() + b"\n")
            if written is not None:
                written()
            await stdin.drain()
        except OSError as error:
            # A closed pipe while GTA still runs: the request may or may not have left.
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE, "The server's GTA stopped reading requests."
            ) from error

    @staticmethod
    def _dispatch(running: _Running, message: dict[str, JsonValue]) -> None:
        """A notification goes to its request's listener; a reply settles its request."""
        method = message.get("method")
        if isinstance(method, str):
            params = _object(message.get("params"))
            request_id = params.get("request_id")
            listener = running.listeners.get(request_id) if isinstance(request_id, int) else None
            if listener is not None:
                listener(method, params)
            return
        reply_id = message.get("id")
        future = running.pending.get(reply_id) if isinstance(reply_id, int) else None
        if future is None or future.done():
            return
        error = message.get("error")
        if isinstance(error, dict):
            data = _object(error.get("data"))
            code = error.get("code")
            future.set_exception(
                GtaCallError(
                    code if isinstance(code, int) else 0, str(data.get("gta_code", "")), data
                )
            )
        else:
            future.set_result(_object(message.get("result")))

    async def _read(self, running: _Running) -> None:
        stdout = running.process.stdout
        assert stdout is not None  # noqa: S101 - created with a pipe
        while line := await stdout.readline():
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if isinstance(message, dict):
                self._dispatch(running, message)
        for future in running.pending.values():
            if not future.done():
                future.set_exception(
                    DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The server's GTA exited.")
                )
        _logger.info("The server's GTA exited")


def _object(value: object) -> dict[str, JsonValue]:
    return value if isinstance(value, dict) else {}


def _route_params(route: GtaRoute) -> dict[str, JsonValue]:
    params: dict[str, JsonValue] = {
        "id": route.route_id,
        "provider": route.provider,
        "key_fingerprint": route.key_fingerprint,
    }
    if route.base_url is not None:
        params["base_url"] = route.base_url
    return params
