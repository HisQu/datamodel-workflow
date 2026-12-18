"""`ChildProcess`: the one owner of "the server keeps a child process alive" (#281, F4).

A child here is a long-lived program the server starts and talks to over its standard input
and output (the check worker today; GTA's `gta serve --stdio` and an NRESE server are the
same job). This owns when it runs, never what it says: the caller owns the protocol over
`streams`.

- It starts on first use, and its `ready` handshake must finish within
  `start_deadline_seconds`, or the start fails and the child is killed.
- A child that exited on its own starts again at the next use, after a back-off:
  immediately the first time, then `back_off_seconds` doubling to `maximum_back_off_seconds`.
  A child that ran for `stable_seconds` before it exited starts the count again.
- `stop` closes its input, waits `stop_grace_seconds` for it to end, then kills it, and
  takes no more uses. A use while stopping or stopped is refused.
- `restart` kills a child its caller can no longer trust (a call past its deadline, a
  broken frame), so the next use starts a fresh one; it counts as an exit of its own.
- Its state is an explicit state machine; `process_id` names the running child for
  diagnostics and memory measurement.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from dataclasses import dataclass
from enum import StrEnum, unique
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.state_machine import StateMachine, Transition
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence

_logger: Final = logging.getLogger(__name__)
_MAXIMUM_FRAME_BYTES: Final = 256 * 1024 * 1024


@unique
class ChildState(StrEnum):
    IDLE = "idle"
    """Not running; the next use starts it."""
    RUNNING = "running"
    STOPPED = "stopped"
    """Stopped for good, with the server."""


@unique
class ChildEvent(StrEnum):
    STARTED = "started"
    EXITED = "exited"
    STOP = "stop"


CHILD_STATE_MACHINE: Final = StateMachine(
    name="child_process",
    transitions=[
        Transition(ChildState.IDLE, ChildEvent.STARTED, ChildState.RUNNING),
        Transition(ChildState.RUNNING, ChildEvent.EXITED, ChildState.IDLE),
        Transition(ChildState.IDLE, ChildEvent.STOP, ChildState.STOPPED),
        Transition(ChildState.RUNNING, ChildEvent.STOP, ChildState.STOPPED),
    ],
)


@dataclass(frozen=True, slots=True)
class ChildTiming:
    start_deadline_seconds: float = 60
    stop_grace_seconds: float = 5
    back_off_seconds: float = 1
    maximum_back_off_seconds: float = 60
    stable_seconds: float = 60


@dataclass(frozen=True, slots=True)
class ChildStreams:
    """The running child's standard input and output, for the caller's protocol."""

    writer: asyncio.StreamWriter
    reader: asyncio.StreamReader


@final
class ChildProcess:
    __slots__ = (
        "_command",
        "_environment",
        "_exits",
        "_lock",
        "_name",
        "_process",
        "_ready",
        "_started_at",
        "_state",
        "_stopped_at",
        "_timing",
    )

    def __init__(
        self,
        command: Sequence[str],
        *,
        name: str,
        environment: Mapping[str, str] | None = None,
        ready: Callable[[ChildStreams], Awaitable[None]] | None = None,
        timing: ChildTiming | None = None,
    ) -> None:
        """`name` says which child in logs and errors (`check-worker`). `environment`: the
        child's whole environment; `None` passes the server's. `ready`: the handshake that
        must finish before the child is used."""
        self._command = tuple(command)
        self._name = name
        self._environment = None if environment is None else dict(environment)
        self._ready = ready
        self._timing = timing or ChildTiming()
        self._state = ChildState.IDLE
        self._process: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()
        self._exits = 0
        """Exits in a row of children that ran shorter than `stable_seconds`."""
        self._started_at = 0.0
        self._stopped_at = 0.0

    @property
    def state(self) -> ChildState:
        return self._state

    @property
    def process_id(self) -> int | None:
        process = self._process
        return process.pid if process is not None and process.returncode is None else None

    async def streams(self) -> ChildStreams:
        """The running child's streams; starts it first if needed. `DEPENDENCY_UNAVAILABLE`
        when it is stopped or cannot start. The back-off is waited outside the lock, so a
        stop never waits for it."""
        async with self._lock:
            if (running := self._running_streams()) is not None:
                return running
            back_off = self._back_off()
        await asyncio.sleep(back_off)
        async with self._lock:
            if (running := self._running_streams()) is not None:
                return running  # another use started it meanwhile
            return await self._start()

    def _running_streams(self) -> ChildStreams | None:
        """Under the lock: the running child's streams; `None` when it must start."""
        process = self._process
        if process is not None and process.returncode is None:
            return _streams_of(process)
        if process is not None:
            self._exited(f"it exited with code {process.returncode}")
        if self._state is ChildState.STOPPED:
            stopped = self._unavailable("it is stopped")
            raise stopped
        return None

    async def restart(self, reason: str) -> None:
        """Kill a child the caller can no longer trust; the next use starts a fresh one."""
        async with self._lock:
            process = self._process
            if process is None:
                return
            await _kill(process)
            self._exited(reason)

    async def stop(self) -> None:
        """Take no more uses; end the child: input closed, then killed after the grace."""
        async with self._lock:
            if self._state is not ChildState.STOPPED:
                self._state = CHILD_STATE_MACHINE.apply(self._state, ChildEvent.STOP)
            process, self._process = self._process, None
            if process is None or process.returncode is not None:
                return
            if process.stdin is not None:
                with contextlib.suppress(OSError):
                    process.stdin.close()
            try:
                await asyncio.wait_for(process.wait(), timeout=self._timing.stop_grace_seconds)
            except TimeoutError:
                await _kill(process)

    async def _start(self) -> ChildStreams:
        try:
            process = await asyncio.create_subprocess_exec(
                *self._command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                env=self._environment,
                limit=_MAXIMUM_FRAME_BYTES,
            )
        except OSError as error:
            self._exits += 1
            self._stopped_at = time.monotonic()
            unstarted = self._unavailable("it could not be started")
            raise unstarted from error
        self._process = process
        self._started_at = time.monotonic()
        self._state = CHILD_STATE_MACHINE.apply(self._state, ChildEvent.STARTED)
        streams = _streams_of(process)
        if self._ready is not None:
            try:
                await asyncio.wait_for(self._ready(streams), self._timing.start_deadline_seconds)
            except Exception as error:  # any broken start: the child is never used half-ready
                await _kill(process)
                self._exited("its start did not finish")
                unready = self._unavailable("its start did not finish")
                raise unready from error
        _logger.info(
            "A child process started", extra=log_fields(child=self._name, process_id=process.pid)
        )
        return streams

    def _exited(self, reason: str) -> None:
        now = time.monotonic()
        stable = now - self._started_at >= self._timing.stable_seconds
        self._exits = 1 if stable else self._exits + 1
        self._stopped_at = now
        self._process = None
        if self._state is ChildState.RUNNING:
            self._state = CHILD_STATE_MACHINE.apply(self._state, ChildEvent.EXITED)
        _logger.warning(
            "A child process ended; the next use starts it again",
            extra=log_fields(child=self._name, reason=reason, exits_in_a_row=self._exits),
        )

    def _back_off(self) -> float:
        """Seconds still to wait before the next start: none before the second exit in a
        row, then the doubling back-off from the last exit."""
        if self._exits < 2:  # the first exit restarts at once
            return 0.0
        timing = self._timing
        wait = min(
            timing.back_off_seconds * 2.0 ** min(self._exits - 2, 32),
            timing.maximum_back_off_seconds,
        )
        return max(0.0, self._stopped_at + wait - time.monotonic())

    def _unavailable(self, why: str) -> DmwError:
        return DmwError(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            f"The {self._name.replace('-', ' ')} is not available: {why}.",
            details={"dependency": self._name.replace("-", "_")},
        )


def _streams_of(process: asyncio.subprocess.Process) -> ChildStreams:
    if process.stdin is None or process.stdout is None:  # created with pipes
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A child process lacks its pipes.")
    return ChildStreams(writer=process.stdin, reader=process.stdout)


async def _kill(process: asyncio.subprocess.Process) -> None:
    """End the child itself, by its own handle (never by name); wait until it is gone."""
    if process.returncode is None:
        with contextlib.suppress(ProcessLookupError):
            process.kill()
        await process.wait()
