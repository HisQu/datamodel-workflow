from __future__ import annotations

import asyncio

import pytest

from dmw.kernel.background_tasks import BackgroundTasks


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
