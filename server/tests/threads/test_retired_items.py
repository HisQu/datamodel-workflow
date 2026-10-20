"""Retired items never run (process-governance.md PG-6): a Thread already running on a
Workflow whose tool is then retired through review stops before its next turn, with an
`item_retired` problem entry that names the tool (Q-99, option a, built provisionally).
Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import ProblemPayload
from tests.threads.hub_support import connected
from tests.threads.process_support import (
    TOOL_RUNS,
    Proposal,
    expand_tool,
    tool_step,
    use,
    workflow,
)

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def test_retiring_a_tool_stops_a_running_thread_before_its_next_turn(
    world: World,
) -> None:
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("expand", step)]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Run the fictional tool",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )

    retirement = Proposal(world)
    tool_id = VersionRef.parse(tool).item_id
    for lifecycle in (
        ItemLifecycle(state=LifecycleState.DEPRECATED, reason="Fictional.", replaced_by="none"),
        ItemLifecycle(state=LifecycleState.RETIRED, reason="Fictional: it writes wrong maps."),
    ):
        await retirement.replace(tool_id, expand_tool().model_copy(update={"lifecycle": lifecycle}))
    await retirement.merge()

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await asyncio.sleep(0.5)
        assert socket.of_type("turn.start") == []

    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    problems = [entry.payload for entry in entries if isinstance(entry.payload, ProblemPayload)]
    assert [problem.problem.code for problem in problems] == ["item_retired"]
    assert "was retired" in problems[0].problem.detail
    assert "it writes wrong maps" in problems[0].problem.detail
    assert problems[0].concerns.step_key == "expand"
