from __future__ import annotations

import asyncio
import threading

import pytest

from dmw.kernel.background_tasks import BackgroundTasks, finish_despite_cancellation


@pytest.mark.asyncio
async def test_waiting_includes_the_work_that_background_work_starts() -> None:
    """A deferred step skip can defer the next one; shutdown must wait for both."""
    background = BackgroundTasks()
    finished: list[str] = []

    async def second() -> None:
        await asyncio.sleep(0)
        finished.append("second")

    async def first() -> None:
        await asyncio.sleep(0)
        background.start(second())
        finished.append("first")

    background.start(first())
    await background.wait()

    assert finished == ["first", "second"]


@pytest.mark.asyncio
async def test_cancelled_work_that_must_finish_finishes_before_the_cancellation_is_raised() -> None:
    """ADR-0035 D5, D8: a worker thread writing a repository, or a rotated token pair being
    stored, never outlives the lock its caller holds."""
    started = threading.Event()
    release = threading.Event()
    finished = threading.Event()

    def work() -> None:
        started.set()
        release.wait(5)
        finished.set()

    caller = asyncio.create_task(finish_despite_cancellation(asyncio.to_thread(work)))
    await asyncio.to_thread(started.wait, 5)
    caller.cancel()
    await asyncio.sleep(0.05)
    assert not caller.done()

    release.set()
    with pytest.raises(asyncio.CancelledError):
        await caller
    assert finished.is_set()
