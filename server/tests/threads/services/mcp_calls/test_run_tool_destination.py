"""Where an agent's `run_tool` run goes (W2-6): to the connector its agent turn runs on,
in that turn's slot, whatever the Thread is attached to meanwhile; once that turn has
ended, nowhere. Two fictional connectors of one host. Fictional data only."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.api.mcp.tools.item_tools import RunTool, RunToolInput
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import AgentSessionKey, ConnectorId
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload
from dmw.threads.protocol.tool_turns import TOOL_RUNS_IN_TURN_FEATURE as TOOL_RUNS_IN_TURN
from dmw.threads.services.turns.runner import Runner
from tests.support import at
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS
from tests.threads.services.mcp_calls.run_tool_support import (
    nth_turn_start,
    reached,
    thread_entries,
    tool_context,
    tool_thread,
    units,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.kernel.ids import TurnId
    from dmw.kernel.refs import VersionRef
    from dmw.threads import LoadedThread
    from dmw.threads.preparation.turn_builder import TurnPlan
    from dmw.threads.services.thread_log.log import EntryDraft
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _busy(socket: FakeConnectorSocket, start: object) -> None:
    """The connector has no free slot for the run now: it may be sent again later."""
    turn_id = str(at(start, "turn_id"))
    socket.push(
        "turn.rejected",
        {
            "turn_id": turn_id,
            "attempt": at(start, "attempt"),
            "retriable": True,
            "problem": finished_payload(turn_id, outcome="failed")["problem"],
        },
    )


async def _other_connector(world: World) -> ConnectorId:
    """The host's second fictional PC."""
    other = ConnectorId.generate()
    world.identity.connectors[other] = world.host
    return other


async def test_a_run_stays_on_its_agent_turns_connector_when_the_thread_moves(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The run goes to the connector its agent turn runs on, in that turn's slot, even when
    the host moves the Thread to another PC while the run is prepared, and again after that
    connector was busy. Its inputs never reach the other PC."""
    loaded, tool, _other = await tool_thread(world, start="automatic")
    thread_id = loaded.thread.thread_id
    elsewhere = await _other_connector(world)
    prepare = Runner.tool_run_draft

    async def moved_while_preparing(
        runner: Runner,
        loaded: LoadedThread,
        plan: TurnPlan,
        *,
        tool: VersionRef,
        parameters: Mapping[str, JsonValue],
        called_in: TurnId | None,
    ) -> EntryDraft:
        await world.threads.hosting.detach(thread_id, world.host)
        await world.threads.hosting.attach(thread_id, elsewhere, world.host)
        return await prepare(
            runner, loaded, plan, tool=tool, parameters=parameters, called_in=called_in
        )

    async with (
        connected(world, features=[TOOL_RUNS, TOOL_RUNS_IN_TURN]) as first,
        connected(world, connector_id=elsewhere, features=[TOOL_RUNS, TOOL_RUNS_IN_TURN]) as moved,
    ):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        agent_start = await nth_turn_start(first, 1)
        first.push("turn.accepted", {"turn_id": at(agent_start, "turn_id"), "attempt": 1})
        agent_turn = await reached(world, agent_start)
        context = await tool_context(
            world, loaded, AgentSessionKey.parse(str(at(agent_start, "agent_session", "key")))
        )
        monkeypatch.setattr(Runner, "tool_run_draft", moved_while_preparing)
        call = asyncio.create_task(
            RunTool().run(context, RunToolInput(tool=tool, inputs={"units": units(world, "Br.")}))
        )
        tool_start = await nth_turn_start(first, 2)
        assert at(tool_start, "called_in") == str(agent_turn)
        _busy(first, tool_start)
        # The hub sets the busy hold-back after the stored requeue: move the clock only once
        # it has handled the rejection, or the hold-back counts from the later time.
        await first.until_handled()
        await reached(world, tool_start, "queued")
        world.clock.advance(timedelta(minutes=1))
        await world.threads.connector_hub.dispatch_thread(thread_id)
        again = await nth_turn_start(first, 3)
        call.cancel()

    assert at(again, "turn_id") == at(tool_start, "turn_id"), "the same run, sent again"
    assert not moved.of_type("turn.start"), "nothing went to the PC the Thread moved to"


async def test_a_run_whose_agent_turn_ended_fails_instead_of_moving(world: World) -> None:
    """A run still waiting for its busy connector when its agent turn finishes does not
    start, and the Thread's next PC does not run it."""
    loaded, tool, _other = await tool_thread(world, start="automatic")
    thread_id = loaded.thread.thread_id
    elsewhere = await _other_connector(world)

    async with (
        connected(world, features=[TOOL_RUNS, TOOL_RUNS_IN_TURN]) as first,
        connected(world, connector_id=elsewhere, features=[TOOL_RUNS, TOOL_RUNS_IN_TURN]) as moved,
    ):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        agent_start = await nth_turn_start(first, 1)
        first.push("turn.accepted", {"turn_id": at(agent_start, "turn_id"), "attempt": 1})
        await reached(world, agent_start)
        context = await tool_context(
            world, loaded, AgentSessionKey.parse(str(at(agent_start, "agent_session", "key")))
        )
        call = asyncio.create_task(
            RunTool().run(context, RunToolInput(tool=tool, inputs={"units": units(world, "Br.")}))
        )
        tool_start = await nth_turn_start(first, 2)
        _busy(first, tool_start)
        await reached(world, tool_start, "queued")
        first.push("turn.finished", finished_payload(str(at(agent_start, "turn_id"))))
        await reached(world, agent_start, "completed")
        world.clock.advance(timedelta(minutes=1))
        await world.threads.hosting.detach(thread_id, world.host)
        await world.threads.hosting.attach(thread_id, elsewhere, world.host)
        with pytest.raises(DmwError):
            await asyncio.wait_for(call, timeout=10)

    assert not moved.of_type("turn.start"), "nothing went to the PC the Thread moved to"
    assert len(first.of_type("turn.start")) == 2, "nor again to the first"
    finished = next(
        e.payload
        for e in await thread_entries(world, loaded)
        if isinstance(e.payload, ToolTurnFinishedPayload)
        and e.payload.turn_id == at(tool_start, "turn_id")
    )
    assert finished.outcome.value == "failed"
    assert finished.problem is not None
    assert finished.problem.code == "illegal_state_transition"
