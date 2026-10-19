"""The threads the check engine owns, and the boundary its native objects never cross.

pyoxigraph and `reasonable` objects are "unsendable": they must be created, used and freed
on one thread. So a whole check run executes on one engine thread, and only DMW's own
plain, immutable values leave it: the report, or a fresh `DmwError` without a cause.

The threads exist between `start` and `stop` (the app's lifespan). Their status is an
explicit state machine; an engine that is not running refuses work with
`CheckEngineUnavailableError`.

Two things could still carry a native object to another thread, and both are closed here:
- a traceback: its frames keep their locals, so a logged or re-raised exception would
  free them wherever the last reference drops. `forget_frame_locals` clears them first;
- a reference cycle: the garbage collector frees it on whichever thread it runs on. The
  run releases its native objects explicitly before it ends (`CheckGraphs.close`).
"""

from __future__ import annotations

import asyncio
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from enum import StrEnum, unique
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import INTERNAL_ERROR_MESSAGE, DmwError, ErrorCode
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from collections.abc import Callable

ENGINE_THREAD_NAME_PREFIX: Final = "dmw-check-engine"
_logger: Final = logging.getLogger(__name__)


@unique
class EngineThreadsState(StrEnum):
    NOT_STARTED = "not_started"
    RUNNING = "running"
    STOPPED = "stopped"


@unique
class EngineThreadsEvent(StrEnum):
    START = "start"
    STOP = "stop"


ENGINE_THREADS_STATE_MACHINE: Final = StateMachine(
    name="check_engine_threads",
    transitions=[
        Transition(
            EngineThreadsState.NOT_STARTED, EngineThreadsEvent.START, EngineThreadsState.RUNNING
        ),
        Transition(EngineThreadsState.RUNNING, EngineThreadsEvent.STOP, EngineThreadsState.STOPPED),
        Transition(
            EngineThreadsState.NOT_STARTED, EngineThreadsEvent.STOP, EngineThreadsState.STOPPED
        ),
    ],
)


class CheckEngineUnavailableError(DmwError):
    """The check engine was asked to run checks while it is not running."""

    state: Final[EngineThreadsState]

    def __init__(self, state: EngineThreadsState) -> None:
        super().__init__(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            f"The check engine is not running (it is {state.value.replace('_', ' ')}).",
            details={"dependency": "check_engine", "state": state.value},
        )
        self.state = state


@final
class EngineThreads:
    """`thread_count` engine threads; each run executes on one of them from start to end."""

    __slots__ = ("_executor", "_state", "_thread_count")

    def __init__(self, thread_count: int) -> None:
        self._thread_count = thread_count
        self._state = EngineThreadsState.NOT_STARTED
        self._executor: ThreadPoolExecutor | None = None

    @property
    def state(self) -> EngineThreadsState:
        return self._state

    def start(self) -> None:
        self._state = ENGINE_THREADS_STATE_MACHINE.apply(self._state, EngineThreadsEvent.START)
        self._executor = ThreadPoolExecutor(
            max_workers=self._thread_count, thread_name_prefix=ENGINE_THREAD_NAME_PREFIX
        )

    async def stop(self) -> None:
        """Refuse new runs at once; return when the runs already accepted have ended."""
        self._state = ENGINE_THREADS_STATE_MACHINE.apply(self._state, EngineThreadsEvent.STOP)
        executor, self._executor = self._executor, None
        if executor is not None:
            await asyncio.to_thread(executor.shutdown, wait=True)

    async def run[ResultT](self, work: Callable[[], ResultT]) -> ResultT:
        """`work`'s result, computed on an engine thread; runs beyond `thread_count` wait.

        `work` must return only plain DMW values. Any exception it raises is logged on the
        engine thread and reaches the caller as a fresh internal `DmwError`."""
        if self._state is not EngineThreadsState.RUNNING or self._executor is None:
            raise CheckEngineUnavailableError(self._state)
        return await asyncio.wrap_future(self._executor.submit(_contained, work))


def forget_frame_locals(error: BaseException) -> None:
    """Clear the locals of the finished frames in `error`'s tracebacks, its causes'
    included, so that keeping the exception (a log record does) keeps no native object
    alive. Frames still executing keep their locals; the run releases those itself."""
    seen: set[int] = set()
    pending: list[BaseException] = [error]
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        traceback.clear_frames(current.__traceback__)
        pending.extend(linked for linked in (current.__cause__, current.__context__) if linked)


def _contained[ResultT](work: Callable[[], ResultT]) -> ResultT:
    try:
        return work()
    except Exception as error:  # a defect: logged here; a fresh error leaves the thread
        forget_frame_locals(error)
        _logger.exception("A check run failed inside the check engine.")
    # Raised outside the handler, so the error has no context that leads back to the run.
    raise DmwError(
        ErrorCode.INTERNAL_ERROR, INTERNAL_ERROR_MESSAGE, details={"component": "check_engine"}
    )
