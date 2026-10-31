"""`run_tool` and a participant's run of a tool (W2-6; processes.md P-5, P-10; ADR-0016):
the agent runs a tool its step gives it, on its turn's connector, inside that turn, and
gets the outputs back (where the run goes: `test_run_tool_destination.py`); a tool the
turn was not given is `tool_not_allowed` and nothing runs; a participant runs a tool
version without a step as the Thread's open turn. Both go out as the existing tool
`turn.start`, step key `ad_hoc`. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.api.mcp.tools.item_tools import RunTool, RunToolInput
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from dmw.threads.domain.message_entries import ToolMention
from dmw.threads.domain.tool_turn_entries import (
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import StepOutputPayload, TurnRequestedPayload
from dmw.threads.protocol.tool_turns import AD_HOC_TOOL_RUN_KEY
from dmw.threads.protocol.tool_turns import TOOL_RUNS_IN_TURN_FEATURE as TOOL_RUNS_IN_TURN
from dmw.threads.protocol.turns import TurnTools
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import at, each
from tests.threads.hub_support import connected
from tests.threads.process_support import (
    TOOL_RUNS,
)
from tests.threads.services.mcp_calls.run_tool_support import (
    finish_run,
    nth_turn_start,
    reached,
    thread_entries,
    tool_context,
    tool_thread,
    units,
)
from tests.threads.support import build_world, threads_settings_toml

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def test_the_agent_runs_a_tool_its_step_gives_it_and_gets_the_outputs(world: World) -> None:
    loaded, tool, _other = await tool_thread(world, start="automatic")
    given = units(world, "Br. Ortwin")
    expanded = units(world, "Brother Ortwin")

    async with connected(world, features=[TOOL_RUNS, TOOL_RUNS_IN_TURN]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        agent_start = await nth_turn_start(socket, 1)
        assert at(agent_start, "tools", "dmw") == ["run_tool", "save_memory"], (
            "item tools add run_tool; D-4 adds saving by the host's KEEP preference"
        )
        note = str(each(agent_start, "input")[-1])
        assert f"expand_abbreviations ({tool})" in note, "the turn note names the tool to run"
        assert "Takes inputs: units (text_units, required), parameters: case_sensitive" in note
        socket.push("turn.accepted", {"turn_id": at(agent_start, "turn_id"), "attempt": 1})
        agent_turn = await reached(world, agent_start)
        context = await tool_context(
            world, loaded, AgentSessionKey.parse(str(at(agent_start, "agent_session", "key")))
        )
        call = asyncio.create_task(
            RunTool().run(context, RunToolInput(tool=tool, inputs={"units": given}))
        )
        tool_start = await nth_turn_start(socket, 2)
        assert at(tool_start, "step_key") == AD_HOC_TOOL_RUN_KEY
        assert at(tool_start, "called_in") == str(agent_turn), "it runs in its turn's slot"
        assert at(tool_start, "tool", "tool", "ref") == tool, "the pinned version runs"
        assert at(tool_start, "tool", "parameters") == {"case_sensitive": False}
        assert at(tool_start, "tool", "inputs", "units", "digest") == jcs_digest(given)
        finish_run(
            socket,
            tool_start,
            {"expanded": {"kind": "text_units", "value": expanded, "digest": jcs_digest(expanded)}},
        )
        result = await asyncio.wait_for(call, timeout=10)

    assert result.output.model_dump(mode="json")["outputs"] == {
        "expanded": {"kind": "text_units", "value": expanded}
    }
    assert result.result_summary["outputs"] == 1
    assert result.recorded_arguments["inputs"] == {"units": jcs_digest(given)}, "no values"
    entries = await thread_entries(world, loaded)
    run = next(
        e.payload
        for e in entries
        if isinstance(e.payload, ToolTurnRequestedPayload) and e.payload.called_in is not None
    )
    assert run.called_in == str(agent_turn)
    assert (run.step_key, run.step) == (None, None)
    assert [e.payload.part for e in entries if isinstance(e.payload, StepOutputPayload)] == [
        "expanded"
    ]
    assert any(isinstance(e.payload, ToolTurnFinishedPayload) for e in entries)
    view = (await world.threads.runner.load(loaded.thread.thread_id)).view
    assert view.open_turn is not None
    assert view.open_turn.turn_id == str(agent_turn), "the run is part of the open agent turn"
    assert not view.open_called_runs


async def test_a_message_that_gives_a_tool_lets_the_reply_turn_run_it(world: World) -> None:
    loaded, tool, _other = await tool_thread(world, start="on_request")

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await world.threads.conversation.append_message(
            loaded.thread.thread_id,
            text=f"Expand this with {tool}",
            mentions=[ToolMention(kind="tool", tool=tool)],
            client_key="give-the-tool",
            actor=world.host,
        )
        reply = await nth_turn_start(socket, 1)

    assert at(reply, "kind") == "reply"
    assert "run_tool" in each(reply, "tools", "dmw")
    assert f"expand_abbreviations ({tool})" in str(each(reply, "input")[-1])


async def test_a_reply_that_may_run_a_tool_requires_tools_of_its_route(world: World) -> None:
    """With no DMW tools of its own, a reply needs tools of its route only because a message
    gave it one to run (W2-6, Sol S3)."""
    no_tools = TurnTools(dmw=[], skill_servers=[], agent_skills=[])
    loaded, tool, _other = await tool_thread(
        world,
        start="on_request",
        settings=world.settings().model_copy(update={"reply_tools": no_tools}),
    )

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await world.threads.conversation.append_message(
            loaded.thread.thread_id,
            text=f"Expand this with {tool}",
            mentions=[ToolMention(kind="tool", tool=tool)],
            client_key="give-the-tool",
            actor=world.host,
        )
        await nth_turn_start(socket, 1)

    request = next(
        e.payload
        for e in await thread_entries(world, loaded)
        if isinstance(e.payload, TurnRequestedPayload)
    )
    assert request.capabilities is not None
    assert "tools" in [requirement.capability for requirement in request.capabilities.requirements]


async def test_a_tool_the_turn_was_not_given_is_refused_and_nothing_runs(world: World) -> None:
    loaded, _tool, other = await tool_thread(world, start="automatic")

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        agent_start = await nth_turn_start(socket, 1)
        socket.push("turn.accepted", {"turn_id": at(agent_start, "turn_id"), "attempt": 1})
        await reached(world, agent_start)
        context = await tool_context(
            world, loaded, AgentSessionKey.parse(str(at(agent_start, "agent_session", "key")))
        )
        with pytest.raises(DmwError) as refused:
            await RunTool().run(context, RunToolInput(tool=other, inputs={}))
        await asyncio.sleep(0.1)
        assert len(socket.of_type("turn.start")) == 1

    assert refused.value.code is ErrorCode.TOOL_NOT_ALLOWED
    entries = await thread_entries(world, loaded)
    assert not [e for e in entries if isinstance(e.payload, ToolTurnRequestedPayload)]


async def test_a_participant_runs_a_tool_version_without_a_step(world: World) -> None:
    loaded, tool, _other = await tool_thread(world, start="on_request")
    given = units(world, "Br. Ortwin")
    expanded = units(world, "Brother Ortwin")

    before = (await world.threads.runner.load(loaded.thread.thread_id)).view.step_progress

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        requested = await world.threads.conversation.request_turn(
            loaded.thread.thread_id,
            turn_kind=TurnKind.STEP,
            step_key=None,
            step=None,
            input_entries={},
            client_key="run-the-tool",
            actor=world.host,
            tool=VersionRef.parse(tool),
            parameters={"case_sensitive": True},
            input_values={"units": given},
        )
        start = await nth_turn_start(socket, 1)
        assert at(start, "step_key") == AD_HOC_TOOL_RUN_KEY
        assert at(start, "tool", "parameters") == {"case_sensitive": True}
        finish_run(
            socket,
            start,
            {"expanded": {"kind": "text_units", "value": expanded, "digest": jcs_digest(expanded)}},
        )
        await socket.wait_for("turn.finished.ack")

    assert isinstance(requested.payload, ToolTurnRequestedPayload)
    assert requested.payload.requested_by == str(world.host)
    assert requested.payload.called_in is None
    view = (await world.threads.runner.load(loaded.thread.thread_id)).view
    assert view.open_turn is None, "the run was the Thread's open turn, and it finished"
    assert view.step_progress["expand"].state == before["expand"].state, "no step moved"
    entries = await thread_entries(world, loaded)
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome.value == "completed"


@pytest_asyncio.fixture
async def short_wait_world(tmp_path: Path) -> AsyncIterator[World]:
    """A fictional world whose `run_tool` waits one second for a run's result."""
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=threads_settings_toml()
        + "\n[threads.mcp_endpoint]\nrun_tool_wait_seconds = 1\n",
    )
    try:
        async with open_mongo_database_connection(settings.mongo) as connection:
            built = await build_world(settings, connection)
            try:
                yield built
            finally:
                await built.threads.shut_down()
                await built.check_engine.stop()
    finally:
        release_test_database(settings)


async def test_a_run_longer_than_the_wait_is_answered_timed_out_and_still_recorded(
    short_wait_world: World,
) -> None:
    """`run_tool_wait_seconds` (Sol S1): the call answers `tool_timed_out` with the run's
    turn, and the run's result still lands in the Thread once the connector reports it."""
    world = short_wait_world
    loaded, tool, _other = await tool_thread(world, start="automatic")
    expanded = units(world, "Brother Ortwin")

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        agent_start = await nth_turn_start(socket, 1)
        socket.push("turn.accepted", {"turn_id": at(agent_start, "turn_id"), "attempt": 1})
        await reached(world, agent_start)
        context = await tool_context(
            world, loaded, AgentSessionKey.parse(str(at(agent_start, "agent_session", "key")))
        )
        given = RunToolInput(tool=tool, inputs={"units": units(world, "Br. Ortwin")})
        with pytest.raises(DmwError) as timed_out:
            # The configured second, not the tool's own two-minute timeout.
            await asyncio.wait_for(RunTool().run(context, given), timeout=10)
        tool_start = await nth_turn_start(socket, 2)
        assert isinstance(tool_start, dict)
        assert "called_in" not in tool_start, "a connector without tool_runs_in_turn/1 gets none"
        finish_run(
            socket,
            tool_start,
            {"expanded": {"kind": "text_units", "value": expanded, "digest": jcs_digest(expanded)}},
        )
        await socket.wait_for("turn.finished.ack")

    assert timed_out.value.code is ErrorCode.TOOL_TIMED_OUT
    assert timed_out.value.details["turn_id"] == at(tool_start, "turn_id")
    finished = [
        e.payload
        for e in await thread_entries(world, loaded)
        if isinstance(e.payload, ToolTurnFinishedPayload)
    ]
    assert [payload.turn_id for payload in finished] == [at(tool_start, "turn_id")]
    assert finished[0].outcome.value == "completed"
