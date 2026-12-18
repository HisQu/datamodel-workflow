"""The check engine in worker processes of the server (#281, F4; Johannes, 18 Dec:
"Child process").

A check run is pure computation that holds Python's GIL for its whole length: on a thread
of the server it stalls every API answer while it runs. Here it runs in check workers
(`check_worker.py`), child processes the server keeps alive through the kernel's one owner
of that job (`dmw.kernel.child_processes`), so the API's event loop only waits on a pipe.
Callers see the kernel's `CheckEngine` port as before.

- `workers` workers, each with one unit of work at a time: one frame in, one frame out.
- A worker starts with the first unit of work, not with the server, so a server or test
  that never checks starts none.
- A worker that dies fails only the work it held: a run's checks each read
  `engine_failed`, never a pass. A run past `deadline_seconds` (a step overshot the run's
  own budget) ends its worker; its checks read `time_limit_exceeded`. Either way the next
  unit of work starts a fresh worker.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, Final, final

from dmw.data.checks.check_worker import (
    CHECK_WORKER,
    FRAME_HEADER_BYTES,
    READY,
    Derive,
    Materialise,
    Refused,
    RunChecks,
    frame,
    frame_length,
    unpickled,
)
from dmw.data.checks.outcomes import cannot_run_result
from dmw.data.native_workers import NativeComponentUnavailableError, NativeThreadsState
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    UNSATISFIABLE_CLASSES_CHECK_ID,
    CannotRunReason,
    CheckKind,
    CheckReport,
    CheckResult,
    DerivedGraph,
    MaterialisedGraph,
)
from dmw.kernel.child_processes import ChildProcess
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.checks.check_worker import WorkUnit
    from dmw.kernel.checks import CheckRequest, DerivationRule, RdfGraphSource
    from dmw.kernel.child_processes import ChildStreams

WORKER_STOPPED: Final = (
    "The check worker stopped during this run; the next look checks again. "
    "The cause is in the server log."
)
WORKER_OVERRAN: Final = (
    "The run went past its time limit by more than one step, so its worker was ended "
    "(data.checks.maximum_run_seconds)."
)


class _WorkerLostError(Exception):
    """The worker died, overran or broke a frame; it has been ended."""

    def __init__(self, reason: CannotRunReason) -> None:
        super().__init__(reason.value)
        self.reason = reason


@final
class ProcessCheckEngine:
    """The `CheckEngine` port over check workers started with `command`."""

    __slots__ = (
        "_cache_identity",
        "_deadline_seconds",
        "_description",
        "_idle",
        "_state",
        "_workers",
    )

    def __init__(
        self,
        command: Sequence[str],
        *,
        description: str,
        cache_identity: str,
        workers: int,
        deadline_seconds: float,
    ) -> None:
        """`description` and `cache_identity`: the work's, as its reports name it and the
        result cache keys it."""
        self._description = description
        self._cache_identity = f"{cache_identity}; in check workers"
        self._deadline_seconds = deadline_seconds
        self._workers = tuple(
            ChildProcess(command, name=CHECK_WORKER, ready=_ready) for _ in range(workers)
        )
        self._idle: asyncio.Queue[ChildProcess] = asyncio.Queue()
        for worker in self._workers:
            self._idle.put_nowait(worker)
        self._state = NativeThreadsState.NOT_STARTED

    @property
    def description(self) -> str:
        return self._description

    @property
    def cache_identity(self) -> str:
        return self._cache_identity

    @property
    def state(self) -> NativeThreadsState:
        return self._state

    @property
    def process_ids(self) -> tuple[int, ...]:
        """The running workers, for diagnostics and memory measurement."""
        return tuple(pid for worker in self._workers if (pid := worker.process_id) is not None)

    def start(self) -> None:
        """Take work; a worker starts with the first unit of it."""
        if self._state is NativeThreadsState.NOT_STARTED:
            self._state = NativeThreadsState.RUNNING

    async def stop(self) -> None:
        """Refuse new work; end every worker (its input closed, then killed after a grace)."""
        self._state = NativeThreadsState.STOPPED
        for worker in self._workers:
            await worker.stop()

    async def run_checks(self, request: CheckRequest) -> CheckReport:
        try:
            outcome = await self._exchange(RunChecks(request))
        except _WorkerLostError as lost:
            return CheckReport(self._description, 0, None, _not_run(request, lost.reason))
        return _expected(outcome, CheckReport)

    async def materialise(self, source: RdfGraphSource) -> MaterialisedGraph:
        try:
            outcome = await self._exchange(Materialise(source))
        except _WorkerLostError:
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                WORKER_STOPPED,
                details={"dependency": CHECK_WORKER.replace("-", "_")},
            ) from None
        return _expected(outcome, MaterialisedGraph)

    async def derive(
        self,
        model: tuple[RdfGraphSource, ...],
        data: tuple[RdfGraphSource, ...],
        rules: tuple[DerivationRule, ...],
    ) -> DerivedGraph:
        try:
            outcome = await self._exchange(Derive(model, data, rules))
        except _WorkerLostError:
            return DerivedGraph(n_triples=b"", problem=WORKER_STOPPED)
        return _expected(outcome, DerivedGraph)

    async def _exchange(self, unit: WorkUnit) -> object:
        """One frame in and one out on an idle worker. A caller that is cancelled does not
        cancel the exchange: the worker stays busy with it until it answers."""
        if self._state is not NativeThreadsState.RUNNING:
            raise NativeComponentUnavailableError(CHECK_WORKER, self._state)
        worker = await self._idle.get()
        exchange = asyncio.ensure_future(self._on(worker, unit))
        exchange.add_done_callback(lambda _: self._idle.put_nowait(worker))
        return await asyncio.shield(exchange)

    async def _on(self, worker: ChildProcess, unit: WorkUnit) -> object:
        streams = await worker.streams()
        try:
            async with asyncio.timeout(self._deadline_seconds):
                streams.writer.write(frame(unit))
                await streams.writer.drain()
                outcome = await _read_frame(streams)
        except TimeoutError:
            await worker.restart("a run went past its deadline")
            raise _WorkerLostError(CannotRunReason.TIME_LIMIT_EXCEEDED) from None
        except (OSError, asyncio.IncompleteReadError, EOFError):
            await worker.restart("it stopped during a run")
            raise _WorkerLostError(CannotRunReason.ENGINE_FAILED) from None
        if isinstance(outcome, Refused):
            raise outcome.error()
        return outcome


async def _ready(streams: ChildStreams) -> None:
    """The worker's first frame says it has built its engine."""
    if await _read_frame(streams) != READY:
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A check worker started without its engine.")


async def _read_frame(streams: ChildStreams) -> object:
    header = await streams.reader.readexactly(FRAME_HEADER_BYTES)
    return unpickled(await streams.reader.readexactly(frame_length(header)))


def _expected[ResultT](outcome: object, kind: type[ResultT]) -> ResultT:
    if not isinstance(outcome, kind):
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A check worker answered out of turn.")
    return outcome


def _not_run(request: CheckRequest, reason: CannotRunReason) -> tuple[CheckResult, ...]:
    """Every check the request names, as not run because its worker was lost."""
    message = WORKER_OVERRAN if reason is CannotRunReason.TIME_LIMIT_EXCEEDED else WORKER_STOPPED
    named: list[tuple[str, CheckKind, str | None]] = []
    if request.run_consistency_checks:
        named.append((CONSISTENCY_CHECK_ID, CheckKind.CONSISTENCY, None))
        named.append((UNSATISFIABLE_CLASSES_CHECK_ID, CheckKind.UNSATISFIABLE_CLASSES, None))
    named.extend((c.check_id, CheckKind.SHAPES, c.title) for c in request.shapes_checks)
    named.extend((c.check_id, CheckKind.TEST_DATA, c.title) for c in request.test_data_checks)
    named.extend(
        (c.check_id, CheckKind.COMPETENCY_QUESTION, c.title)
        for c in request.competency_question_checks
    )
    results: list[CheckResult] = []
    for check_id, kind, title in named:
        result = cannot_run_result(check_id, kind, reason, message)
        results.append(result if title is None else replace(result, title=title))
    return tuple(results)
