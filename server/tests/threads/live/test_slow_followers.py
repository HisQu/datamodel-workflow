"""A browser that stops reading holds up nobody (threads.md T-15): what the live hub sends it
waits in that browser's own queue, never in a connector's or a request's turn; a browser
further behind than its queue holds is closed, and it connects again with the same
`subscribe`, from the last entry it has. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from pydantic import TypeAdapter

from dmw.kernel.ids import TurnId
from dmw.threads import TurnState
from dmw.threads.events import TurnProgressed
from dmw.threads.live.hub import LiveHub, LivePolicy
from dmw.threads.live.messages import ServerToBrowserMessage, TurnProgressMessage
from dmw.threads.protocol.progress import MessageDeltaEvent
from tests.support import at
from tests.threads.connector_hub.test_agent_slot_wait import (
    _FIRST_QUESTION,
    _ask,
    _free_thread,
    _run,
)
from tests.threads.hub_support import connected
from tests.threads.waiting import turn_in_state, wait_until

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

_QUEUED = 2
"""The messages a browser's queue holds in these tests."""


class Browser:
    """Reads what it is sent until it stops reading; from then on a send waits until the
    test ends."""

    def __init__(self) -> None:
        self.messages: list[ServerToBrowserMessage] = []
        self.closed = False
        self._reading = True
        self._test_ended = asyncio.Event()

    async def send(self, text: str) -> None:
        if not self._reading:
            await self._test_ended.wait()
        self.messages.append(TypeAdapter(ServerToBrowserMessage).validate_json(text))

    async def close(self) -> None:
        self.closed = True

    def stop_reading(self) -> None:
        self._reading = False

    def end_test(self) -> None:
        self._test_ended.set()


async def test_a_browser_that_stops_reading_holds_up_no_connector(world: World) -> None:
    """Sol probe b89514 (SOT-06a): the connector hub's receive loop handles `turn.accepted`
    by announcing the Thread's state, which the live hub sends to every follower; a follower
    that waited there kept the connector's `turn.finished` from being handled."""
    thread_id = await _free_thread(world)
    browser = Browser()
    following = world.threads.live.open(browser, world.host)
    async with connected(world) as socket:
        try:
            await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
            await world.threads.live.subscribe(following, thread_id, 0)
            await _ask(world, thread_id, _FIRST_QUESTION, "stalled-follower-ask")
            await socket.wait_for("turn.start")
            start = at(socket.of_type("turn.start")[0], "payload")
            browser.stop_reading()

            await _run(socket, start)

            await turn_in_state(world, str(at(start, "turn_id")), TurnState.COMPLETED)
        finally:
            browser.end_test()
    world.threads.live.close(following)


async def test_a_browser_further_behind_than_its_queue_is_closed_and_the_others_get_all(
    world: World,
) -> None:
    """The browser is closed rather than followed without bound (the gorilla/websocket hub's
    full send buffer); what waited for it is dropped, since it subscribes again."""
    thread_id = await _free_thread(world)
    hub = LiveHub(
        world.threads.reads,
        LivePolicy(
            maximum_backfill_entries=1000,
            maximum_subscriptions_per_connection=5,
            maximum_queued_messages_per_connection=_QUEUED,
        ),
    )
    stalled, reading = Browser(), Browser()
    behind = hub.open(stalled, world.host)
    current = hub.open(reading, world.host)
    await hub.subscribe(behind, thread_id, 0)
    await hub.subscribe(current, thread_id, 0)
    stalled.stop_reading()
    sent_before = len(stalled.messages)
    progress = [
        TurnProgressed(
            thread_id=thread_id,
            turn_id=TurnId.generate(),
            progress_sequence=1,
            events=(MessageDeltaEvent(kind="message_delta", message_index=0, text=f"Part {n}"),),
        )
        for n in range(_QUEUED + 3)
    ]

    try:
        async with asyncio.timeout(5):
            for event in progress:
                await hub.on_turn_progressed(event)
        await wait_until(_closed(stalled), "the stalled browser's socket to close")
    finally:
        stalled.end_test()

    received = [
        (message.turn_id, message.events)
        for message in reading.messages
        if isinstance(message, TurnProgressMessage)
    ]
    assert received == [(str(event.turn_id), list(event.events)) for event in progress]
    assert behind.closed
    assert len(stalled.messages) == sent_before, "what waited for it is dropped"
    hub.close(current)


def _closed(browser: Browser) -> Callable[[], Awaitable[bool | None]]:
    async def closed() -> bool | None:
        return True if browser.closed else None

    return closed
