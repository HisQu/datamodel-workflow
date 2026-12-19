"""Spec (#281, F4): `ChildProcess`, the one owner of a child the server keeps alive. It
starts on first use, starts again at once after its first exit and backs off after the
next, stops when no use has held it for its idle time, refuses use once stopped and leaves
no child behind. Each child is a Python process
this test starts, which waits for its input to close."""

from __future__ import annotations

import asyncio
import sys
import time
from typing import Final

import pytest

from dmw.kernel.child_processes import ChildProcess, ChildState, ChildTiming
from dmw.kernel.errors import DmwError, ErrorCode

pytestmark = pytest.mark.asyncio

WAITS_FOR_INPUT: Final = (sys.executable, "-c", "import sys; sys.stdin.read()")
BACK_OFF: Final = 0.5


async def test_a_child_starts_on_use_and_backs_off_after_its_second_exit_in_a_row() -> None:
    child = ChildProcess(
        WAITS_FOR_INPUT,
        name="fictional-child",
        timing=ChildTiming(back_off_seconds=BACK_OFF, stable_seconds=600),
    )
    try:
        await child.streams()
        first = child.process_id
        assert first is not None

        await child.restart("a fictional reason")
        started = time.monotonic()
        await child.streams()
        assert time.monotonic() - started < BACK_OFF  # the first exit restarts at once
        assert child.process_id not in {None, first}

        await child.restart("a fictional reason")
        started = time.monotonic()
        await child.streams()
        assert time.monotonic() - started >= BACK_OFF  # the second in a row waits
    finally:
        await child.stop()


async def test_a_stopped_child_is_gone_and_refuses_use() -> None:
    child = ChildProcess(WAITS_FOR_INPUT, name="fictional-child")
    await child.streams()

    await child.stop()

    assert (child.state, child.process_id) == (ChildState.STOPPED, None)
    with pytest.raises(DmwError) as refused:
        await child.streams()
    assert refused.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE


async def test_an_idle_child_stops_and_the_next_use_starts_it_again() -> None:
    child = ChildProcess(
        WAITS_FOR_INPUT, name="fictional-child", timing=ChildTiming(idle_stop_seconds=0.02)
    )
    try:
        async with child.use():
            first = child.process_id
            await asyncio.sleep(0.05)  # longer than the idle time: a held child keeps running
            assert child.process_id == first
        deadline = time.monotonic() + 10
        while child.state is ChildState.RUNNING:
            assert time.monotonic() < deadline, "the idle child never stopped"
            await asyncio.sleep(0.01)
        assert child.state is ChildState.IDLE  # stopped, to start again on use

        started = time.monotonic()
        async with child.use():
            assert child.process_id not in {None, first}
        assert time.monotonic() - started < BACK_OFF  # a planned stop needs no back-off
    finally:
        await child.stop()
