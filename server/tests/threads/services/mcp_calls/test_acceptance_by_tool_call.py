"""Spec: mcp-endpoint.md, Handling one tool call, step 2. The connector starts the agent as it
sends `turn.accepted`, so the agent's first tool call can reach the server before the hub
has stored the acceptance. A call from the turn's own agent session while the turn is
still `dispatched` is its acceptance; a call from any other session, or for another
Thread's turn, is refused and accepts nothing. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import AgentSessionKey, ThreadId, TurnId
from dmw.threads.domain.lifecycles import TurnState
from tests.support import at
from tests.threads.batch_support import finish, started_turns
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _start(world: World, key: str) -> ThreadId:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title=f"Fictional entry {key}",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key=key,
    )
    return loaded.thread.thread_id


async def _state(world: World, turn_id: str) -> TurnState:
    turn = await world.threads.storage.turns.find(TurnId.parse(turn_id))
    assert turn is not None
    return turn.state


async def _refused(world: World, thread_id: ThreadId, key: AgentSessionKey) -> None:
    with pytest.raises(DmwError) as refused:
        await world.threads.tool_support.active_turn(thread_id, key)
    assert refused.value.code is ErrorCode.NO_ACTIVE_TURN


async def test_only_the_turns_own_session_accepts_a_dispatched_turn_by_calling(
    world: World,
) -> None:
    first, second = await _start(world, "first"), await _start(world, "second")
    async with connected(world) as socket:
        for thread_id in (first, second):
            await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start", count=2)
        starts = {str(start["thread_id"]): start for start in started_turns(socket)}
        turn = {thread_id: str(starts[str(thread_id)]["turn_id"]) for thread_id in (first, second)}
        session = {
            thread_id: AgentSessionKey.parse(
                str(at(starts[str(thread_id)], "agent_session", "key"))
            )
            for thread_id in (first, second)
        }
        assert await _state(world, turn[first]) is TurnState.DISPATCHED

        # Another Thread's session, and a session that does not exist: refused.
        await _refused(world, first, session[second])
        await _refused(world, first, AgentSessionKey.generate())
        assert await _state(world, turn[first]) is TurnState.DISPATCHED
        assert await _state(world, turn[second]) is TurnState.DISPATCHED, "nor the caller's own"

        # The turn's own session: its first call is the acceptance.
        active = await world.threads.tool_support.active_turn(first, session[first])
        assert active.turn.state is TurnState.RUNNING
        accepted = await world.threads.storage.turns.find(TurnId.parse(turn[first]))
        assert accepted is not None
        assert accepted.state is TurnState.RUNNING
        assert accepted.accepted_at is not None
        assert await _state(world, turn[second]) is TurnState.DISPATCHED

        # The connector's `turn.accepted` arrives after the call and changes nothing; once the
        # turn has finished, its session's calls are refused again.
        await finish(socket, turn[first])
        assert await _state(world, turn[first]) is TurnState.COMPLETED
        await _refused(world, first, session[first])
