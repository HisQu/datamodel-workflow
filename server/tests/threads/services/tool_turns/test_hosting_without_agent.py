"""A Workflow of tool and person steps runs without an LLM (the orchestrator's finding on
start-route-choice): with no agent step left to run, automatic hosting takes the person's PC
with no route, the Thread goes live, and its tool step runs. Replies to the agent still need
a route. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.refs import VersionRef
from tests.support import at
from tests.threads.fictional_threads import capability_report
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, expand_tool, tool_step, use, workflow

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def test_a_workflow_of_tool_steps_goes_live_and_runs_without_any_llm(world: World) -> None:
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
        client_key="start-without-llm",
    )
    thread_id = loaded.thread.thread_id
    # A PC with no agent and no API key: nothing could run an LLM there.
    without_llms = {**capability_report(), "agents": [], "api_routes": []}

    async with connected(world, features=[TOOL_RUNS], report=without_llms) as socket:
        host = await world.threads.automatic_hosting.for_actor(thread_id, world.host)
        assert host is not None
        assert (host.connector_id, host.route) == (world.connector_id, None)
        await world.threads.hosting.attach(thread_id, host.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")

    assert at(start, "step_key") == "expand"
    assert at(start, "route") == {"kind": "tool_runtime", "runtime": "node"}
