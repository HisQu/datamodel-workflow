"""A browser that stops reading holds up nobody (threads.md T-15): what the live hub sends it
waits in that browser's own queue, never in a connector's or a request's turn; a browser
further behind than its queue holds is closed, and it connects again with the same
`subscribe`, from the last entry it has. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from pydantic import TypeAdapter

from dmw.threads import TurnState
from dmw.threads.live.messages import ServerToBrowserMessage
from tests.support import at
from tests.threads.connector_hub.test_agent_slot_wait import (
    _FIRST_QUESTION,
    _ask,
    _free_thread,
    _record,
    _run,
)
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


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

            await _record(world, str(at(start, "turn_id")), TurnState.COMPLETED)
        finally:
            browser.end_test()
    world.threads.live.close(following)
