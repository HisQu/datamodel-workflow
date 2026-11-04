"""The server saves a live Thread whose PC stayed away past the grace (T-8): its list line, the
stored record the Thread list reads, says what its page says, and the list's live feed is told
(W-22 X02, one status on a Thread's list line and its page). Fictional people and devices only."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.threads import thread_facts
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.events import ThreadListingChanged
from tests.threads.hub_support import connected
from tests.threads.services.thread_actions.test_host_move import _start

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_the_offline_save_moves_the_list_line_and_tells_the_list(world: World) -> None:
    """Spec: W-22 X02; the orchestrator, 4 Nov 13:01, from the walks of 4 Nov
    (dmw-sandbox-badge-states-walk-c35754e5-b84a, dmw-sandbox-tool-run-walk-3b5f486f-3dad): after
    the server saved a Run whose PC stayed away, its page said saved while the Runs list, even
    after a full page load, still showed it connected and working."""
    thread_id = await _start(world, with_workflow=False)
    async with connected(world):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
    told: list[ThreadId] = []

    async def heard(event: ThreadListingChanged) -> None:
        told.append(event.thread_id)

    world.events.subscribe(ThreadListingChanged, heard)
    world.clock.advance(timedelta(seconds=61))
    await world.threads.maintenance.sweep()

    page = thread_facts(await world.threads.reads.overview(thread_id))
    line = await world.threads.reads.listing(thread_id)
    assert page.state is ThreadState.SAVED
    assert line is not None
    assert (line.state, line.projection.display_status) == (
        page.state,
        page.projection.display_status,
    )
    assert thread_id in told, "the list's live feed hears of the saved Thread"
