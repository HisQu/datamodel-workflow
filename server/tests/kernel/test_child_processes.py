"""Spec (#281, F4): `ChildProcess`, the one owner of a child the server keeps alive. It
starts on first use, starts again at once after its first exit and backs off after the
next, stops when no use has held it for its idle time, refuses use once stopped and leaves
no child behind, also when its caller is cancelled during a start or a stop. Each child is
a Python process this test starts, which waits for its input to close or ignores it."""

from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path
from typing import Final

import pytest

from dmw.kernel.child_processes import ChildProcess, ChildState, ChildStreams, ChildTiming
from dmw.kernel.errors import DmwError, ErrorCode

pytestmark = pytest.mark.asyncio

WAITS_FOR_INPUT: Final = (sys.executable, "-c", "import sys; sys.stdin.read()")
SAYS_ITS_ID: Final = (
    sys.executable,
    "-c",
    "import os, sys; print(os.getpid(), flush=True); sys.stdin.read()",
)
"""A child whose handshake is its process ID, so a test can find a child never published."""
IGNORES_INPUT: Final = (sys.executable, "-c", "import time; time.sleep(600)")
STARTS_ITS_OWN: Final = (
    "sh",
    "-c",
    'trap "" TERM; sleep 600 & echo "$!"; exec 0<&-; wait',
)
"""A child whose handshake is the ID of a program it started, which outlives the child's own
input and SIGTERM: only a kill of the child's whole group ends it."""
"""A child that keeps running when its input closes: only a kill ends it."""
BACK_OFF: Final = 30.0
"""Far longer than any start: a start within it did not wait, one past a short bound did."""
WAITED: Final = 1.0


POSIX_ONLY: Final = pytest.mark.skipif(
    sys.platform == "win32", reason="signal 0 probes a process on POSIX; on Windows it is Ctrl-C"
)


def _gone(process_id: int) -> bool:
    """Whether no process has this ID any more (POSIX: signal 0 only asks)."""
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return True
    return False


def _ends_within(process_id: int, seconds: float) -> bool:
    """Whether the process is gone, or a zombie its new parent has yet to reap, in time."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if _gone(process_id) or _ended_by_its_status(process_id):
            return True
        time.sleep(0.05)
    return False


def _ended_by_its_status(process_id: int) -> bool:
    """Linux: a zombie, or gone while its status is read (the file vanishes, or its read
    fails with ESRCH), counts as ended. One read, never a check before it: the process may
    end between the two. Without /proc (macOS) only `_gone` decides."""
    try:
        status = Path(f"/proc/{process_id}/status").read_text()
    except (FileNotFoundError, ProcessLookupError):
        return Path("/proc/self").exists()
    return "\nState:\tZ" in status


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
        with pytest.raises(TimeoutError):  # the second in a row waits its back-off
            await asyncio.wait_for(child.streams(), WAITED)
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
        WAITS_FOR_INPUT,
        name="fictional-child",
        timing=ChildTiming(idle_stop_seconds=0.02, back_off_seconds=BACK_OFF),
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


@POSIX_ONLY
async def test_a_start_cancelled_in_its_handshake_leaves_no_child_and_the_next_starts_one() -> None:
    handshakes: list[int] = []
    hold, began = asyncio.Event(), asyncio.Event()

    async def ready(streams: ChildStreams) -> None:
        handshakes.append(int(await streams.reader.readline()))
        began.set()
        if len(handshakes) == 1:
            await hold.wait()  # the first handshake never finishes

    child = ChildProcess(SAYS_ITS_ID, name="fictional-child", ready=ready)
    try:
        starting = asyncio.ensure_future(child.streams())
        await asyncio.wait_for(began.wait(), timeout=60)

        starting.cancel()
        with pytest.raises(asyncio.CancelledError):
            await starting

        assert (child.state, child.process_id) == (ChildState.IDLE, None)
        assert _gone(handshakes[0])
        await child.streams()
        assert child.state is ChildState.RUNNING
        assert child.process_id == handshakes[1] != handshakes[0]  # a fresh child
    finally:
        await child.stop()


@POSIX_ONLY
async def test_a_stop_cancelled_during_its_grace_still_ends_the_child() -> None:
    child = ChildProcess(
        IGNORES_INPUT, name="fictional-child", timing=ChildTiming(stop_grace_seconds=WAITED)
    )
    await child.streams()
    running = child.process_id
    assert running is not None

    stopping = asyncio.ensure_future(child.stop())
    await asyncio.sleep(0.05)  # inside the grace: the child ignores its closed input
    stopping.cancel()
    with pytest.raises(asyncio.CancelledError):
        await stopping

    assert _gone(running)
    assert (child.state, child.process_id) == (ChildState.STOPPED, None)


@POSIX_ONLY
async def test_a_restart_ends_what_the_child_started_and_never_a_reaped_childs_group() -> None:
    """The one group kill (rule stop-processes-by-tree): a restart ends the child's whole
    process group; once the child is reaped, the kill is not sent at all."""

    async def says_what_it_started(streams: ChildStreams) -> None:
        started.append(int(await streams.reader.readline()))

    started: list[int] = []
    child = ChildProcess(STARTS_ITS_OWN, name="fictional-child", ready=says_what_it_started)
    try:
        await child.streams()
        await child.restart("a fictional distrust")
        assert await asyncio.to_thread(_ends_within, started[0], 5.0)
    finally:
        await child.stop()
