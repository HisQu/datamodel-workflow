"""Spec: papercuts timing witness: connector waits follow their condition under gate load."""

from __future__ import annotations

import asyncio

import pytest

from tests.threads.support import FakeConnectorSocket
from tests.threads.waiting import wait_until

pytestmark = pytest.mark.asyncio


async def test_a_delayed_ack_waits_for_the_requested_count_despite_other_frames(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Spec: T1-05: a second acknowledgement after five seconds still meets the real deadline.
    loop = asyncio.get_running_loop()
    clock, elapsed = loop.time, 0.0
    monkeypatch.setattr(loop, "time", lambda: clock() + elapsed)
    socket = FakeConnectorSocket()
    await socket.send('{"type":"turn.finished.ack"}')

    async def later() -> None:
        nonlocal elapsed
        await socket.send('{"type":"unrelated"}')
        elapsed = 5.1
        for _ in range(3):
            await asyncio.sleep(0)  # Dispatch due timers and their waiting tasks before the ack.
        await socket.send('{"type":"turn.finished.ack"}')

    sending = asyncio.create_task(later())
    try:
        await socket.wait_for("turn.finished.ack", count=2)
        assert len(socket.of_type("turn.finished.ack")) == 2
    finally:
        sending.cancel()
        await asyncio.gather(sending, return_exceptions=True)


async def test_a_missing_ack_still_has_a_bounded_wait() -> None:
    socket = FakeConnectorSocket()
    with pytest.raises(TimeoutError, match=r"1 turn.finished.ack frame"):
        await socket.wait_for("turn.finished.ack", within=0.01)


async def test_an_earlier_ack_cannot_satisfy_the_next_requests_wait() -> None:
    socket = FakeConnectorSocket()
    await socket.send('{"type":"turn.finished.ack","in_reply_to":"earlier"}')
    with pytest.raises(TimeoutError):
        await socket.wait_for("turn.finished.ack", in_reply_to="current", within=0.01)
    await socket.send('{"type":"turn.finished.ack","in_reply_to":"current"}')
    await socket.wait_for("turn.finished.ack", in_reply_to="current", within=0.01)


async def test_a_persisted_condition_is_rechecked_until_it_is_available() -> None:
    available = False

    async def publish() -> None:
        nonlocal available
        await asyncio.sleep(0.02)
        available = True

    async def read() -> str | None:
        return "persisted proposal" if available else None

    publishing = asyncio.create_task(publish())
    try:
        assert await wait_until(read, "the proposal", within=1) == "persisted proposal"
    finally:
        publishing.cancel()
        await asyncio.gather(publishing, return_exceptions=True)
