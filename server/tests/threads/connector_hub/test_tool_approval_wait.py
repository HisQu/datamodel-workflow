"""A tool step whose version the host's PC has not approved waits, not fails (TR-B1-01):
the connector's retriable `tool_consent_required` puts the turn back in the queue, its record
and the Thread's overview say it waits for the approval, the Thread may still be snoozed, and
the same turn is sent again until the connector accepts it once approved, which wakes the
snooze as work starting does. Fictional data only."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.api.routes.threads.open_turn_bodies import OpenTurnBody
from dmw.kernel.ids import TurnId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.placements import PlacementEvent, PlacementState
from tests.support import at
from tests.threads.fictional_threads import capability_report
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, expand_tool, tool_step, use, workflow

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads.persistence.turns import TurnRecord
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _tool_thread(world: World) -> ThreadId:
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("expand", step)]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Expand a fictional entry",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings().model_copy(update={"route": None}),
        actor=world.host,
        client_key="start-awaiting-approval",
    )
    return loaded.thread.thread_id


def _not_approved(socket: FakeConnectorSocket, start: object) -> None:
    turn_id = str(at(start, "turn_id"))
    socket.push(
        "turn.rejected",
        {
            "turn_id": turn_id,
            "attempt": at(start, "attempt"),
            "retriable": True,
            "problem": {
                "type": "urn:dmw:error:tool_consent_required",
                "title": "Approve this tool on the host's PC",
                "status": 403,
                "detail": "This fictional tool version has not run on this PC before.",
                "instance": f"urn:dmw:connector-message:{turn_id}",
                "code": "tool_consent_required",
                "request_id": turn_id,
                "details": {},
            },
        },
    )


async def _record(world: World, start: object, state: TurnState) -> TurnRecord:
    turn_id = TurnId.parse(str(at(start, "turn_id")))
    for _ in range(100):
        turn = await world.threads.storage.turns.find(turn_id)
        if turn is not None and turn.state is state:
            return turn
        await asyncio.sleep(0.02)
    pytest.fail(f"the turn never reached {state.value}")


async def _placement(world: World, thread_id: ThreadId, state: PlacementState) -> PlacementState:
    """The host's placement of the Thread once it is `state`, or as it stays."""
    placement = await world.threads.storage.placements.find(world.host, thread_id)
    for _ in range(100):
        if placement.state is state:
            break
        await asyncio.sleep(0.02)
        placement = await world.threads.storage.placements.find(world.host, thread_id)
    return placement.state


async def test_a_tool_waiting_for_approval_waits_and_runs_once_the_pc_accepts_it(
    world: World,
) -> None:
    thread_id = await _tool_thread(world)
    without_llms = {**capability_report(), "agents": [], "api_routes": []}
    async with connected(world, features=[TOOL_RUNS], report=without_llms) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        first = at(socket.of_type("turn.start")[0], "payload")
        _not_approved(socket, first)

        waiting = await _record(world, first, TurnState.QUEUED)
        assert waiting.awaiting_approval
        body = OpenTurnBody.of(await world.threads.reads.overview(thread_id))
        assert body is not None
        assert (body.state, body.awaiting_approval) == (TurnState.QUEUED, True)
        thread = await world.threads.storage.threads.find(thread_id)
        assert thread is not None
        snoozed = await world.threads.placements.place(
            world.host,
            thread,
            PlacementEvent.SNOOZE,
            snoozed_until=world.clock.now() + timedelta(hours=1),
        )
        assert snoozed.state is PlacementState.SNOOZED, "waiting for an approval is not work"

        # The owner approves it on the PC; the server sends the same turn again.
        world.clock.advance(timedelta(minutes=1))
        await world.threads.connector_hub.dispatch_thread(thread_id)
        await socket.wait_for("turn.start", count=2)
        again = at(socket.of_type("turn.start")[1], "payload")
        assert at(again, "turn_id") == at(first, "turn_id")
        socket.push(
            "turn.accepted", {"turn_id": at(again, "turn_id"), "attempt": at(again, "attempt")}
        )
        running = await _record(world, again, TurnState.RUNNING)
        woke = await _placement(world, thread_id, PlacementState.WOKE)

    assert not running.awaiting_approval
    assert woke is PlacementState.WOKE, "work starting once approved wakes the snooze (F44)"
    log = (await world.threads.runner.load(thread_id)).view
    assert log.step_progress["expand"].state.value == "in_progress", "the step never failed"
