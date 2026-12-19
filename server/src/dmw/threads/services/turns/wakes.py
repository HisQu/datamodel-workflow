"""When a Thread advances: soon after the append that made something due, in the background
(threads.md T-7; F162). A request is answered once its own entry is written, and preparing what
became due, however long that takes, holds up no request, no connector message and no other
Thread's recovery. The runner decides, prepares and records; this owns only when.

- One woken advance of a Thread runs at a time. A wake while it runs leaves one more behind
  it, which reads the log after it; further wakes join that one, so no wake is lost and none
  piles up.
- At most `MAXIMUM_WOKEN_ADVANCES` run at once across Threads: startup recovery wakes every
  open Thread.
- A failure is logged; the Thread's next wake or the next start's recovery tries again. The
  log stays the truth, so nothing is stored here.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.kernel.background_tasks import BackgroundTasks
from dmw.kernel.keyed_locks import KeyedLocks
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId

_logger: Final = logging.getLogger(__name__)
MAXIMUM_WOKEN_ADVANCES: Final = 8
"""Woken advances that run at once, for different Threads: a thousand at once would each hold
a loaded path and wait on the same database."""


class Advancing(Protocol):
    """The runner's `advance`, looked up at each call."""

    async def advance(self, thread_id: ThreadId, *, run_builtins: bool = True) -> None: ...

    async def builtin_waiting(self, thread_id: ThreadId) -> bool: ...


@final
class RunnerWakes:
    __slots__ = ("_closed", "_locks", "_runner", "_slots", "_tasks", "_waiting")

    def __init__(self, runner: Advancing) -> None:
        self._runner = runner
        self._tasks = BackgroundTasks()
        self._locks = KeyedLocks()
        """One woken advance of a Thread at a time; the next waits behind it."""
        self._waiting: set[ThreadId] = set()
        """Threads with a woken advance that has not read the log yet."""
        self._slots = asyncio.Semaphore(MAXIMUM_WOKEN_ADVANCES)
        self._closed = False

    @property
    def idle(self) -> bool:
        """Whether no woken advance runs or waits."""
        return self._tasks.idle

    def wake(self, thread_id: ThreadId) -> None:
        """Advance the Thread soon, in the background, and return at once. Call from the
        event loop, after the append that can change what is due. Once closed, a wake does
        nothing: what is due stays in the log for the next start's recovery."""
        if self._closed or thread_id in self._waiting:
            return
        self._waiting.add(thread_id)
        self._tasks.start(self._advance(thread_id))

    async def advance_in_request(self, thread_id: ThreadId) -> None:
        """Advance within a request: decide, record and dispatch now; a built-in tool that
        became due runs right after, woken, so the request never waits for it (#281, F1)."""
        await self._runner.advance(thread_id, run_builtins=False)
        if await self._runner.builtin_waiting(thread_id):
            self.wake(thread_id)

    def close(self) -> None:
        """Take no more wakes, for shutdown; those already woken still run or wait."""
        self._closed = True

    async def settled(self, timeout_seconds: float | None = None) -> None:
        """Wait until no woken advance is left, those they woke included. After
        `timeout_seconds`, what is left is cancelled: the log keeps what is due, and the next
        start's recovery advances it again (T-11)."""
        await self._tasks.wait(timeout_seconds)

    async def _advance(self, thread_id: ThreadId) -> None:
        read = False
        try:
            async with self._locks.held(thread_id), self._slots:
                # Unmarked before the log is read, so a wake from now on runs again after.
                self._waiting.discard(thread_id)
                read = True
                await self._runner.advance(thread_id)
        except Exception:
            _logger.exception(
                "A woken advance failed; the Thread's next wake or recovery tries again",
                extra=log_fields(thread_id=str(thread_id)),
            )
        finally:
            if not read:  # cancelled before its turn: the mark is this run's own
                self._waiting.discard(thread_id)
