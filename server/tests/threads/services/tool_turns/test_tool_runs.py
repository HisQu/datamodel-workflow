"""Tool runs of `tool_runs/2` (the tool-agnostic connector, design shape A): the server sends the
tool, its own SDK and the `request.json` that SDK reads, and each frozen input as a file set the
running connector reads by path and checks by digest; a result's outputs take the kinds the run
declared; a result naming an SDK this server does not send fails. Fictional data only."""

from __future__ import annotations

import base64
import hashlib
import json
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ConnectorId, TurnId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolValueOutput
from dmw.threads.protocol.tool_runs import (
    TOOL_RUNS_V2_FEATURE,
    file_set_line,
    tool_run_input_digest,
)
from dmw.threads.tool_runs.sdk_files import sdk_identity, shipped_lock
from tests.support import at
from tests.threads.frozen_scopes.test_source_inputs import _scope_thread
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, expand_tool, tool_step, use, workflow
from tests.threads.services.tool_turns.test_tool_turns import _entries, _start
from tests.threads.tool_run_support import finish_run, run_of, runtime_of
from tests.threads.waiting import wait_for_item, wait_until

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads import LoadedThread, ToolApprovalName
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

EXPANDED: Final[JsonValue] = [
    {
        "unit": "u1",
        "text": "An invented entry.",
        "text_sha256": "sha256:" + "0" * 64,
        "source_map": [],
    }
]


async def _expand_run(world: World) -> LoadedThread:
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("expand", step)]))
    version = await proposal.merge()
    return await _start(world, pipeline, version)


async def test_a_tool_run_carries_its_tool_sdk_and_request_and_its_outputs_take_declared_kinds(
    world: World,
) -> None:
    loaded = await _expand_run(world)
    async with connected(world, features=[TOOL_RUNS_V2_FEATURE]) as socket:
        welcome = at(socket.of_type("connection.welcome")[0], "payload", "features")
        assert isinstance(welcome, list)
        assert TOOL_RUNS_V2_FEATURE in welcome
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        assert isinstance(start, dict)
        assert "tool" not in start, "a tool_runs/2 connector gets the run, not a tool turn"
        run = run_of(start)
        assert at(start, "input_digest") == tool_run_input_digest(run)
        assert run.sdk.version == shipped_lock().current
        assert [file.name for file in run.sdk.files] == ["dmw-tool-sdk.mjs"]
        request = json.loads(run.request.text)
        assert request["format"] == "dmw-tool-request/2"
        assert request["tool"] == {"name": run.tool.name, "ref": run.tool.ref}
        assert run.file_sets == {}
        assert run.workspace_files == {}
        assert all(output.upload is None for output in run.outputs.values())
        await finish_run(socket, start, {"expanded": EXPANDED})

    entries = await _entries(world, loaded)
    outputs = [e.payload for e in entries if isinstance(e.payload, StepOutputPayload)]
    assert [output.part for output in outputs] == ["expanded"]
    assert isinstance(outputs[0].output, ToolValueOutput)
    assert outputs[0].output.value == EXPANDED
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.runtime is not None
    assert finished.runtime.sdk_digest == sdk_identity(run.sdk.version, ".mjs")


@pytest.mark.parametrize("setting", [None, "ask_in_app", "automatic"])
async def test_a_run_carries_its_pcs_tool_approval_setting(
    world: World, setting: ToolApprovalName | None
) -> None:
    """Johannes, 3 Nov 18:47: the PC's tool approval is a setting in the web app. The server
    sends its owner's choice with each run, outside `run`; a PC that never chose gets the
    default, Automatic (built provisionally, awaiting acceptance)."""
    if setting is not None:
        world.identity.approvals[world.connector_id] = setting
    loaded = await _expand_run(world)
    async with connected(world, features=[TOOL_RUNS_V2_FEATURE]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        assert at(start, "approval") == (setting or "automatic")
        assert at(start, "input_digest") == tool_run_input_digest(run_of(start)), "not in `run`"
        await finish_run(socket, start, {"expanded": EXPANDED})


async def test_a_tool_its_pcs_owner_switched_off_there_does_not_start_on_that_pc(
    world: World,
) -> None:
    """Johannes, 14 Dec 13:20: a person opts out of tools in their own settings for the PC,
    never by a prompt. Every version of the tool is refused there unstarted, as
    `item_tools_denied` with its reason; a tool switched off on another PC still runs."""
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("expand", step)]))
    loaded = await _start(world, pipeline, await proposal.merge())
    tool_id = VersionRef.parse(tool).item_id
    world.identity.switched_off[ConnectorId.generate()] = frozenset({tool_id})
    world.identity.switched_off[world.connector_id] = frozenset({tool_id})

    async with connected(world, features=[TOOL_RUNS_V2_FEATURE]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        refused = await wait_for_item(
            lambda: _entries(world, loaded),
            lambda entry: isinstance(entry.payload, ToolTurnFinishedPayload),
            "the refused tool turn's finish",
        )
        assert socket.of_type("turn.start") == []

    finished = refused.payload
    assert isinstance(finished, ToolTurnFinishedPayload)
    assert finished.problem is not None
    assert finished.problem.code == "item_tools_denied"
    assert finished.problem.details["reason"] == "switched_off_on_pc"


async def test_a_result_naming_an_sdk_this_server_did_not_send_fails(world: World) -> None:
    loaded = await _expand_run(world)
    async with connected(world, features=[TOOL_RUNS_V2_FEATURE]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        other = "sha256-jcs:" + "f" * 64
        await finish_run(
            socket, start, {"expanded": EXPANDED}, runtime=runtime_of(start, sdk=other)
        )

    entries = await _entries(world, loaded)
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.problem is not None
    assert finished.problem.code == "tool_failed"
    assert not [e for e in entries if isinstance(e.payload, StepOutputPayload)]


async def test_a_scope_is_a_file_set_only_its_running_connector_reads(world: World) -> None:
    loaded = await _scope_thread(world)
    async with connected(world, features=[TOOL_RUNS_V2_FEATURE]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        run = run_of(start)
        turn_id = TurnId.parse(str(at(start, "turn_id")))
        reference = run.file_sets["units"]
        assert json.loads(run.request.text)["inputs"]["units"]["files"] is True
        assert at(start, "file_read", "url") is not None
        file_sets = world.threads.file_sets
        page = await file_sets.page(turn_id, world.connector_id, "units", offset=0, limit=2000)
        assert page.digest == reference.digest
        assert page.file_count == reference.file_count == 1
        assert page.next_offset is None
        digest = hashlib.sha256()
        for listed in page.entries:
            digest.update(file_set_line(listed).encode())
        assert f"sha256:{digest.hexdigest()}" == reference.digest
        entry = page.entries[0]
        assert entry.path == "units/00000000"
        assert isinstance(entry.label, dict)
        assert entry.label["kind"] == "document"
        contents = await file_sets.contents(turn_id, world.connector_id, "units", [entry.path])
        data = base64.b64decode(contents.files[0].base64)
        assert f"sha256:{hashlib.sha256(data).hexdigest()}" == entry.digest
        assert len(data) == entry.size_bytes == reference.total_bytes
        assert await file_sets.content(turn_id, world.connector_id, "units", entry.path) == data
        with pytest.raises(DmwError):
            await file_sets.page(turn_id, ConnectorId.generate(), "units", offset=0, limit=10)
        with pytest.raises(DmwError):
            await file_sets.contents(turn_id, world.connector_id, "units", ["units/00000001"])
        with pytest.raises(DmwError):
            await file_sets.contents(turn_id, world.connector_id, "units", ["../units/00000000"])
        await finish_run(socket, start, {"expanded": []})

        async def ended() -> bool | None:
            try:
                await file_sets.page(turn_id, world.connector_id, "units", offset=0, limit=10)
            except DmwError:
                return True
            return None

        assert await wait_until(ended, "the file set's reads to end with its run")
