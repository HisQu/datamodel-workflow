"""A tool step's run takes values for its parameters (ADR-0032 D7; built provisionally,
awaiting acceptance): a value goes to the tool in place of the parameter's default, and one
that does not fit is refused. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from dmw.threads.protocol.tool_turns import ToolRunRequest
from tests.support import at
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


async def test_a_tool_steps_run_takes_a_value_for_a_parameter(world: World) -> None:
    """ADR-0032 D7, built provisionally, awaiting acceptance: a run's value for a tool
    parameter goes to the tool in place of its default; one that does not fit is refused."""
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("expand", step, start="on_request")]))
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Run a fictional tool with a value",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(await proposal.merge())}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        with pytest.raises(DmwError) as refused:
            await world.threads.conversation.request_turn(
                thread_id,
                turn_kind=TurnKind.STEP,
                step_key="expand",
                step=None,
                input_entries={},
                input_values={"case_sensitive": "yes"},
                client_key="run-unfitting",
                actor=world.host,
            )
        assert refused.value.details["rule"] == "invalid_value"
        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="expand",
            step=None,
            input_entries={},
            input_values={"case_sensitive": True},
            client_key="run-case-sensitive",
            actor=world.host,
        )
        await socket.wait_for("turn.start")
        request = ToolRunRequest.model_validate(
            at(socket.of_type("turn.start")[0], "payload", "tool")
        )
        assert request.parameters == {"case_sensitive": True}
