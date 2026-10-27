"""A mirror fetch's Git work in worker threads runs to its end even when the fetch is
cancelled, so locks and the grant are never released while a thread still writes
(ADR-0035 D5)."""

from __future__ import annotations

import asyncio
import threading

import pytest

from dmw.content.git_host.upstream_fetch import _to_the_end


@pytest.mark.asyncio
async def test_a_cancelled_caller_waits_for_its_thread_before_it_stops() -> None:
    started = threading.Event()
    release = threading.Event()
    finished = threading.Event()

    def work() -> None:
        started.set()
        release.wait(5)
        finished.set()

    caller = asyncio.create_task(_to_the_end(work))
    await asyncio.to_thread(started.wait, 5)
    caller.cancel()
    await asyncio.sleep(0.05)
    assert not caller.done()

    release.set()
    with pytest.raises(asyncio.CancelledError):
        await caller
    assert finished.is_set()
