"""A connector turn runs for its host only while they may read its project (SOT-01b): a send
asks module A again, and a refusal ends the turn with its reason. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.threads import TurnState
from dmw.threads.domain.turn_entries import TurnFinishedPayload
from tests.support import at
from tests.threads.connector_hub.test_connector_hub import _turn_state, _workflow_thread
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_turn_whose_host_lost_read_access_ends_on_reconnect_unsent(world: World) -> None:
    loaded = await _workflow_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
    # Sent, never accepted: a reconnect sends it again while the host may read the project.
    world.project_readers.ended.add(world.host)
    tokens_before = dict(world.tokens.issued)

    async with connected(world) as again:
        await again.until_handled()
        assert again.of_type("turn.start") == [], "nothing goes to the connector"
    assert world.tokens.issued == tokens_before, "no new MCP token"
    assert await _turn_state(world.threads, turn_id) is TurnState.FAILED
    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    (finished,) = (e.payload for e in entries if isinstance(e.payload, TurnFinishedPayload))
    assert finished.problem is not None
    assert (finished.problem.code, finished.problem.details) == (
        "permission_denied",
        {"reason": "project_access_ended"},
    )
