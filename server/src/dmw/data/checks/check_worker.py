"""The check worker: a child process of the server that runs check work (#281, F4).

`python -m dmw.data.checks.worker_main SETTINGS_JSON` builds the embedded engine from
`data.checks` and serves it; any other engine serves its own `CheckWork` the same way
(`serve`). This module is never run as `__main__`: the frames name its classes by this
module's name, which both ends must import alike. The server keeps the worker alive
(`dmw.kernel.child_processes`) and talks to it through `worker_engine.ProcessCheckEngine`.

The protocol is narrow, one unit of work at a time: one frame in (the method and its
arguments, such as one `CheckRequest`), one frame out (the result, such as one
`CheckReport`, or a refusal as plain values). A frame is an 8-byte big-endian length and a
pickle. Pickle is safe here only because both ends are this server's own code of the same
version, started by the server itself; nothing else writes to the worker's input. The first
frame out says the worker is ready. Its standard output carries frames only: anything else
the work prints goes to its standard error, the server's log.

The worker ends the moment its input hangs up, also mid-work (POSIX): it runs in a session
of its own (`dmw.kernel.child_processes`), so a signal to the server's group never reaches
it, and a server that dies or stops is seen only as its input closing.
"""

from __future__ import annotations

import logging
import os
import pickle
import select
import struct
import sys
import threading
from dataclasses import dataclass
from typing import IO, TYPE_CHECKING, Final, Protocol

from dmw.kernel.errors import INTERNAL_ERROR_MESSAGE, DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue

    from dmw.kernel.checks import (
        CheckReport,
        CheckRequest,
        DerivationRule,
        DerivedGraph,
        MaterialisedGraph,
        RdfGraphSource,
    )

_logger: Final = logging.getLogger(__name__)
_LENGTH: Final = struct.Struct(">Q")
CHECK_WORKER: Final = "check-worker"
READY: Final = "ready"


class CheckWork(Protocol):
    """An engine's work on the calling thread: what a worker serves."""

    def run_checks_now(self, request: CheckRequest) -> CheckReport: ...

    def materialise_now(self, source: RdfGraphSource) -> MaterialisedGraph: ...

    def derive_now(
        self,
        model: tuple[RdfGraphSource, ...],
        data: tuple[RdfGraphSource, ...],
        rules: tuple[DerivationRule, ...],
    ) -> DerivedGraph: ...


@dataclass(frozen=True, slots=True)
class RunChecks:
    request: CheckRequest

    def on(self, work: CheckWork) -> CheckReport:
        return work.run_checks_now(self.request)


@dataclass(frozen=True, slots=True)
class Materialise:
    source: RdfGraphSource

    def on(self, work: CheckWork) -> MaterialisedGraph:
        return work.materialise_now(self.source)


@dataclass(frozen=True, slots=True)
class Derive:
    model: tuple[RdfGraphSource, ...]
    data: tuple[RdfGraphSource, ...]
    rules: tuple[DerivationRule, ...]

    def on(self, work: CheckWork) -> DerivedGraph:
        return work.derive_now(self.model, self.data, self.rules)


type WorkUnit = RunChecks | Materialise | Derive
"""One frame in."""


@dataclass(frozen=True, slots=True)
class Refused:
    """A `DmwError` of the work, as plain values that cross the process boundary."""

    code: ErrorCode
    message: str
    details: dict[str, JsonValue]

    def error(self) -> DmwError:
        return DmwError(self.code, self.message, details=self.details)


def frame(value: object) -> bytes:
    payload = pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL)
    return _LENGTH.pack(len(payload)) + payload


def frame_length(header: bytes) -> int:
    (length,) = _LENGTH.unpack(header)
    return int(length)


FRAME_HEADER_BYTES: Final = _LENGTH.size


def unpickled(payload: bytes) -> object:
    """A frame's value; only ever from this server's own worker or server (module doc)."""
    return pickle.loads(payload)  # noqa: S301 - both ends are this server's own code


def serve(build: Callable[[], CheckWork]) -> None:
    """Build the work, then answer frames on standard input until it closes, one at a time,
    on this thread. Standard output is set aside for frames first, so nothing the build or
    the work prints can reach the server as a frame."""
    frames_out = os.fdopen(os.dup(sys.stdout.fileno()), "wb")
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())  # stray output goes to the log
    sys.stdout = sys.stderr
    frames_in = sys.stdin.buffer
    _end_when_the_input_hangs_up(frames_in.fileno())
    work = build()
    _write(frames_out, READY)
    while (payload := _read(frames_in)) is not None:
        unit = unpickled(payload)
        del payload  # nothing of one run is held while the worker waits for the next
        answer = _answer(work, unit)
        del unit
        _write(frames_out, answer)
        del answer


def _end_when_the_input_hangs_up(input_fd: int) -> None:
    """End this process once the server's end of its input closes, even while a unit of work
    runs on the main thread: no worker outlives its server. A thread waits for the hang-up
    alone (no event asked for, so data arriving never wakes it) and reads nothing. Windows,
    where a child shares the server's console group, keeps the end at the input's close."""
    if not hasattr(select, "poll"):
        return
    hang_up = select.poll()
    hang_up.register(input_fd, 0)  # POLLHUP and POLLERR are always reported

    def wait_for_the_hang_up() -> None:
        hang_up.poll()
        os._exit(0)

    threading.Thread(target=wait_for_the_hang_up, name="input-hang-up", daemon=True).start()


def _answer(work: CheckWork, unit: object) -> object:
    if not isinstance(unit, RunChecks | Materialise | Derive):
        return Refused(
            ErrorCode.INTERNAL_ERROR, INTERNAL_ERROR_MESSAGE, {"component": CHECK_WORKER}
        )
    try:
        return unit.on(work)
    except DmwError as error:
        return Refused(error.code, error.message, dict(error.details))
    except Exception:
        _logger.exception("Work failed inside the check worker.")
    return Refused(ErrorCode.INTERNAL_ERROR, INTERNAL_ERROR_MESSAGE, {"component": CHECK_WORKER})


def _write(out: IO[bytes], value: object) -> None:
    out.write(frame(value))
    out.flush()


def _read(frames_in: IO[bytes]) -> bytes | None:
    """The next frame's payload; `None` once the input closed, also within a frame: a
    truncated frame is never unpickled."""
    header = frames_in.read(FRAME_HEADER_BYTES)
    if len(header) < FRAME_HEADER_BYTES:
        return None
    length = frame_length(header)
    payload = frames_in.read(length)
    return payload if len(payload) == length else None
