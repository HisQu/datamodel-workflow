"""Threads that own native objects, and the boundary those objects never cross. Module D
has two such components: the check engine (`checks/engine.py`) and the knowledge store
(`knowledge/store/oxigraph_store.py`).

pyoxigraph and `reasonable` objects are "unsendable": they must be created, used and freed
on one thread. So a unit of work (a whole check run, one store operation) executes on one
of the component's threads, and only DMW's own plain, immutable values leave it: the
result, or a fresh `DmwError` without a cause.

The threads exist between `start` and `stop` (the app's lifespan). Their status is an
explicit state machine; a component that is not running refuses work with
`NativeComponentUnavailableError`.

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

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import INTERNAL_ERROR_MESSAGE, DmwError
from dmw.kernel.state_machine import StateMachine, Transition
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Callable

_logger: Final = logging.getLogger(__name__)


@unique
class NativeThreadsState(StrEnum):
    NOT_STARTED = "not_started"
    RUNNING = "running"
    STOPPED = "stopped"


@unique
class NativeThreadsEvent(StrEnum):
    START = "start"
    STOP = "stop"


NATIVE_THREADS_STATE_MACHINE: Final = StateMachine(
    name="native_threads",
    transitions=[
        Transition(
            NativeThreadsState.NOT_STARTED, NativeThreadsEvent.START, NativeThreadsState.RUNNING
        ),
        Transition(NativeThreadsState.RUNNING, NativeThreadsEvent.STOP, NativeThreadsState.STOPPED),
        Transition(
            NativeThreadsState.NOT_STARTED, NativeThreadsEvent.STOP, NativeThreadsState.STOPPED
        ),
    ],
)


def native_thread_name_prefix(component: str) -> str:
    """The name prefix of a component's threads, such as `dmw-check-engine`."""
    return f"dmw-{component}"


class NativeComponentUnavailableError(DmwError):
    """A component was asked to work while it is not running."""

    component: Final[str]
    state: Final[NativeThreadsState]

    def __init__(self, component: str, state: NativeThreadsState) -> None:
        super().__init__(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            f"The {component.replace('-', ' ')} is not running "
            f"(it is {state.value.replace('_', ' ')}).",
            details={"dependency": component.replace("-", "_"), "state": state.value},
        )
        self.component = component
        self.state = state


@final
class NativeThreads:
    """`thread_count` threads of one component; each unit of work executes on one of them
    from start to end."""

    __slots__ = ("_component", "_executor", "_state", "_thread_count")

    def __init__(self, thread_count: int, *, component: str) -> None:
        self._component = component
        self._thread_count = thread_count
        self._state = NativeThreadsState.NOT_STARTED
        self._executor: ThreadPoolExecutor | None = None

    @property
    def state(self) -> NativeThreadsState:
        return self._state

    def start(self) -> None:
        self._state = NATIVE_THREADS_STATE_MACHINE.apply(self._state, NativeThreadsEvent.START)
        self._executor = ThreadPoolExecutor(
            max_workers=self._thread_count,
            thread_name_prefix=native_thread_name_prefix(self._component),
        )

    async def stop(self) -> None:
        """Refuse new work at once; return when the work already accepted has ended."""
        self._state = NATIVE_THREADS_STATE_MACHINE.apply(self._state, NativeThreadsEvent.STOP)
        executor, self._executor = self._executor, None
        if executor is not None:
            await asyncio.to_thread(executor.shutdown, wait=True)

    async def run[ResultT](self, work: Callable[[], ResultT]) -> ResultT:
        """`work`'s result, computed on one of the threads; work beyond `thread_count` waits.

        `work` must return only plain DMW values. A `DmwError` it raises reaches the caller
        as a fresh copy without cause or traceback; any other exception is logged on the
        thread and reaches the caller as a fresh internal `DmwError`."""
        if self._state is not NativeThreadsState.RUNNING or self._executor is None:
            raise NativeComponentUnavailableError(self._component, self._state)
        return await asyncio.wrap_future(self._executor.submit(_contained, work, self._component))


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


def _contained[ResultT](work: Callable[[], ResultT], component: str) -> ResultT:
    known: DmwError | None = None
    try:
        return work()
    except DmwError as error:  # an expected failure: its plain values leave the thread
        forget_frame_locals(error)
        known = DmwError(error.code, error.message, details=error.details)
    except Exception as error:  # a defect: logged here; a fresh error leaves the thread
        forget_frame_locals(error)
        _logger.exception(
            "Work failed inside a native component.", extra=log_fields(component=component)
        )
    # Raised outside the handler, so the error has no context that leads back to the work.
    if known is not None:
        raise known
    raise DmwError(
        ErrorCode.INTERNAL_ERROR,
        INTERNAL_ERROR_MESSAGE,
        details={"component": component.replace("-", "_")},
    )
