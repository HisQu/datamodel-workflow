"""`BackgroundTasks`: work a service starts and returns from at once, which shutdown and
tests wait for before the resources it uses close."""

from __future__ import annotations

import asyncio
import contextlib
from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Coroutine
    from logging import Logger

    from pydantic import JsonValue


@final
class BackgroundTasks:
    __slots__ = ("_pending",)

    def __init__(self) -> None:
        self._pending: set[asyncio.Task[None]] = set()

    def start(self, work: Coroutine[object, object, None]) -> None:
        """Run `work` in the background. Call from the event loop."""
        task = asyncio.get_running_loop().create_task(work)
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    @property
    def idle(self) -> bool:
        """Whether no work started here is unfinished."""
        return all(task.done() for task in self._pending)

    async def wait(self, timeout_seconds: float | None = None) -> None:
        """Wait until none is left, including work the awaited work started. After
        `timeout_seconds`, what is left is cancelled."""
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(timeout_seconds):
                # A finished task leaves `_pending` only once the loop runs its callback,
                # and gathering finished tasks does not yield to the loop: wait for the
                # unfinished ones only.
                while unfinished := [task for task in self._pending if not task.done()]:
                    await asyncio.gather(*unfinished, return_exceptions=True)


async def ended_or_logged(
    work: Awaitable[object], logger: Logger, part: str, **facts: JsonValue
) -> bool:
    """Whether `work` ended. Its failure is logged as `part`'s, with `facts`, and the rest goes
    on: one Run's part of a round, or one step of it, holds up no other."""
    try:
        await work
    except DmwError as error:
        fields = log_fields(**facts, error_code=error.code.identifier)
        logger.warning("%s failed; the rest goes on", part, extra=fields)
    except Exception:
        logger.exception(
            "%s failed unexpectedly; the rest goes on", part, extra=log_fields(**facts)
        )
    else:
        return True
    return False


async def finish_despite_cancellation[ResultT](work: Awaitable[ResultT]) -> ResultT:
    """Await `work` to its end even if the caller is cancelled meanwhile, then raise the
    cancellation. For work that must not stop half-way or outlive the lock its caller
    holds: a worker thread writing to a repository, or persisting a token pair a provider
    has just rotated."""
    task = asyncio.ensure_future(work)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        while not task.done():
            try:
                await asyncio.wait({task})
            except asyncio.CancelledError:
                continue
        if not task.cancelled():
            task.exception()  # retrieved: the cancellation is what the caller gets
        raise
