"""`run_tool` and a participant's run of a tool (W2-6; processes.md P-5, P-10; ADR-0016):
the agent runs a tool its step gives it, on the Thread's connector, inside its own turn,
and gets the outputs back; a tool the turn was not given is `tool_not_allowed` and nothing
runs; a participant runs a tool version without a step as the Thread's open turn. Both go
out as the existing tool `turn.start`, step key `ad_hoc`. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.accounts import AccountRole, Principal
from dmw.api.mcp.tool_framework import ToolContext
from dmw.api.mcp.tools.item_tools import RunTool, RunToolInput
from dmw.content.public.process import PromptContent, StepContent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, TurnId
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from dmw.threads.domain.entries import AgentMention, ToolMention
from dmw.threads.domain.tool_turn_entries import (
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import StepOutputPayload, TurnRequestedPayload
from dmw.threads.protocol.tool_turns import AD_HOC_TOOL_RUN_KEY
from dmw.threads.protocol.tool_turns import TOOL_RUNS_IN_TURN_FEATURE as TOOL_RUNS_IN_TURN
from dmw.threads.protocol.turns import TurnTools
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import FakePins, at, each
from tests.threads.hub_support import connected
from tests.threads.process_support import (
    TOOL_RUNS,
    Proposal,
    expand_tool,
    guideline_tool,
    use,
    workflow,
)
from tests.threads.support import build_world, threads_settings_toml

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.threads import LoadedThread, ThreadEntry
    from dmw.threads.domain.settings import ThreadSettings
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

NO_USAGE: Final[JsonValue] = {
    "records": [],
    "total": {
        "input_tokens": None,
        "output_tokens": None,
        "cached_input_tokens": None,
        "reasoning_tokens": None,
        "cost": None,
    },
}


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _units(world: World, text: str) -> JsonValue:
    return [
        {
            "unit": str(world.document),
            "text": text,
            "text_sha256": "sha256:" + "1" * 64,
            "source_map": [],
        }
    ]


def _agent_step(prompt: str, tool: str) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "agent",
                "name": "Expand with the tool",
                "description": "",
                "prompt": prompt,
                "placeholders": {},
                "inputs": {},
                "skills": [],
                "tools": {"dmw": [], "item_tools": [tool], "skill_servers": []},
                "output": {"kind": "text"},
                "session": {"mode": "isolated"},
                "context_compaction": {"method": "none", "version": 1, "parameters": {}},
                "requirements": [
                    {"capability": "text", "equals": True},
                    {"capability": "tools", "equals": True},
                ],
                "limits": None,
            },
        }
    )


async def _thread(
    world: World, *, start: str, settings: ThreadSettings | None = None
) -> tuple[LoadedThread, str, str]:
    """A Thread on a one-step Workflow whose agent step may run the expand tool, which is
    merged; and a second merged tool the step does not give."""
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    other = await proposal.add(guideline_tool())
    prompt = await proposal.add(PromptContent(kind="prompt", name="Expand", text="Expand it."))
    step = await proposal.add(_agent_step(prompt, tool))
    pipeline = await proposal.add(workflow([use("expand", step, start=start)]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Expand with a tool",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=settings or world.settings(),
        actor=world.host,
        client_key="start",
    )
    return loaded, tool, other


async def _running(world: World, start: object) -> TurnId:
    turn_id = TurnId.parse(str(at(start, "turn_id")))
    for _ in range(100):
        turn = await world.threads.storage.turns.find(turn_id)
        if turn is not None and turn.state.value == "running":
            break
        await asyncio.sleep(0.02)
    return turn_id


async def _context(world: World, loaded: LoadedThread, key: AgentSessionKey) -> ToolContext:
    thread_id = loaded.thread.thread_id
    return ToolContext(
        content=world.content,
        threads=world.threads,
        loaded=await world.threads.runner.load(thread_id),
        active=await world.threads.tool_support.active_turn(thread_id, key),
        principal=Principal(user_id=world.host, account_role=AccountRole.MEMBER),
        pins=FakePins(),
        settings=world.threads.settings.mcp_endpoint,
    )


async def _tool_start(socket: FakeConnectorSocket, count: int) -> object:
    """The `count`-th `turn.start` the connector was sent, once it arrives."""
    for _ in range(200):
        starts = socket.of_type("turn.start")
        if len(starts) >= count:
            return at(starts[count - 1], "payload")
        await asyncio.sleep(0.02)
    pytest.fail("the tool run was never sent to the connector")


def _finish(socket: FakeConnectorSocket, start: object, outputs: JsonValue) -> None:
    turn_id = str(at(start, "turn_id"))
    socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
    socket.push(
        "turn.finished",
        {
            "turn_id": turn_id,
            "attempt": 1,
            "outcome": "completed",
            "tool_run": {
                "runtime": {"runtime": "node", "runtime_version": "24.3.0", "sdk_version": "1.0.0"},
                "run_digest": at(start, "tool", "run_digest"),
                "memoized": False,
                "outputs": outputs,
                "usage": NO_USAGE,
            },
            "provider_contact": "none",
            "problem": None,
            "started_at": "2026-10-28T09:00:00.000Z",
            "finished_at": "2026-10-28T09:00:01.000Z",
        },
    )


async def _entries(world: World, loaded: LoadedThread) -> list[ThreadEntry]:
    return list(await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200))


async def test_the_agent_runs_a_tool_its_step_gives_it_and_gets_the_outputs(world: World) -> None:
    loaded, tool, _other = await _thread(world, start="automatic")
    given = _units(world, "Br. Ortwin")
    expanded = _units(world, "Brother Ortwin")

    async with connected(world, features=[TOOL_RUNS, TOOL_RUNS_IN_TURN]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        agent_start = await _tool_start(socket, 1)
        assert at(agent_start, "tools", "dmw") == ["run_tool"], "a step with item tools gets it"
        note = str(each(agent_start, "input")[-1])
        assert f"expand_abbreviations ({tool})" in note, "the turn note names the tool to run"
        assert "Takes inputs: units (text_units, required), parameters: case_sensitive" in note
        socket.push("turn.accepted", {"turn_id": at(agent_start, "turn_id"), "attempt": 1})
        agent_turn = await _running(world, agent_start)
        context = await _context(
            world, loaded, AgentSessionKey.parse(str(at(agent_start, "agent_session", "key")))
        )
        call = asyncio.create_task(
            RunTool().run(context, RunToolInput(tool=tool, inputs={"units": given}))
        )
        tool_start = await _tool_start(socket, 2)
        assert at(tool_start, "step_key") == AD_HOC_TOOL_RUN_KEY
        assert at(tool_start, "called_in") == str(agent_turn), "it runs in its turn's slot"
        assert at(tool_start, "tool", "tool", "ref") == tool, "the pinned version runs"
        assert at(tool_start, "tool", "parameters") == {"case_sensitive": False}
        assert at(tool_start, "tool", "inputs", "units", "digest") == jcs_digest(given)
        _finish(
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
    entries = await _entries(world, loaded)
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
    loaded, tool, _other = await _thread(world, start="on_request")

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await world.threads.conversation.append_message(
            loaded.thread.thread_id,
            text=f"@agent expand this with {tool}",
            mentions=[AgentMention(kind="agent"), ToolMention(kind="tool", tool=tool)],
            client_key="give-the-tool",
            actor=world.host,
        )
        reply = await _tool_start(socket, 1)

    assert at(reply, "kind") == "reply"
    assert "run_tool" in each(reply, "tools", "dmw")
    assert f"expand_abbreviations ({tool})" in str(each(reply, "input")[-1])


async def test_a_reply_that_may_run_a_tool_requires_tools_of_its_route(world: World) -> None:
    """With no DMW tools of its own, a reply needs tools of its route only because a message
    gave it one to run (W2-6, Sol S3)."""
    no_tools = TurnTools(dmw=[], skill_servers=[], agent_skills=[])
    loaded, tool, _other = await _thread(
        world,
        start="on_request",
        settings=world.settings().model_copy(update={"reply_tools": no_tools}),
    )

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await world.threads.conversation.append_message(
            loaded.thread.thread_id,
            text=f"@agent expand this with {tool}",
            mentions=[AgentMention(kind="agent"), ToolMention(kind="tool", tool=tool)],
            client_key="give-the-tool",
            actor=world.host,
        )
        await _tool_start(socket, 1)

    request = next(
        e.payload
        for e in await _entries(world, loaded)
        if isinstance(e.payload, TurnRequestedPayload)
    )
    assert request.capabilities is not None
    assert "tools" in [requirement.capability for requirement in request.capabilities.requirements]


async def test_a_tool_the_turn_was_not_given_is_refused_and_nothing_runs(world: World) -> None:
    loaded, _tool, other = await _thread(world, start="automatic")

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        agent_start = await _tool_start(socket, 1)
        socket.push("turn.accepted", {"turn_id": at(agent_start, "turn_id"), "attempt": 1})
        await _running(world, agent_start)
        context = await _context(
            world, loaded, AgentSessionKey.parse(str(at(agent_start, "agent_session", "key")))
        )
        with pytest.raises(DmwError) as refused:
            await RunTool().run(context, RunToolInput(tool=other, inputs={}))
        await asyncio.sleep(0.1)
        assert len(socket.of_type("turn.start")) == 1

    assert refused.value.code is ErrorCode.TOOL_NOT_ALLOWED
    entries = await _entries(world, loaded)
    assert not [e for e in entries if isinstance(e.payload, ToolTurnRequestedPayload)]


async def test_a_participant_runs_a_tool_version_without_a_step(world: World) -> None:
    loaded, tool, _other = await _thread(world, start="on_request")
    given = _units(world, "Br. Ortwin")
    expanded = _units(world, "Brother Ortwin")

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
        start = await _tool_start(socket, 1)
        assert at(start, "step_key") == AD_HOC_TOOL_RUN_KEY
        assert at(start, "tool", "parameters") == {"case_sensitive": True}
        _finish(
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
    entries = await _entries(world, loaded)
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
    loaded, tool, _other = await _thread(world, start="automatic")
    expanded = _units(world, "Brother Ortwin")

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        agent_start = await _tool_start(socket, 1)
        socket.push("turn.accepted", {"turn_id": at(agent_start, "turn_id"), "attempt": 1})
        await _running(world, agent_start)
        context = await _context(
            world, loaded, AgentSessionKey.parse(str(at(agent_start, "agent_session", "key")))
        )
        given = RunToolInput(tool=tool, inputs={"units": _units(world, "Br. Ortwin")})
        with pytest.raises(DmwError) as timed_out:
            # The configured second, not the tool's own two-minute timeout.
            await asyncio.wait_for(RunTool().run(context, given), timeout=10)
        tool_start = await _tool_start(socket, 2)
        assert isinstance(tool_start, dict)
        assert "called_in" not in tool_start, "a connector without tool_runs_in_turn/1 gets none"
        _finish(
            socket,
            tool_start,
            {"expanded": {"kind": "text_units", "value": expanded, "digest": jcs_digest(expanded)}},
        )
        await socket.wait_for("turn.finished.ack")

    assert timed_out.value.code is ErrorCode.TOOL_TIMED_OUT
    assert timed_out.value.details["turn_id"] == at(tool_start, "turn_id")
    finished = [
        e.payload
        for e in await _entries(world, loaded)
        if isinstance(e.payload, ToolTurnFinishedPayload)
    ]
    assert [payload.turn_id for payload in finished] == [at(tool_start, "turn_id")]
    assert finished[0].outcome.value == "completed"
