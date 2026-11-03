"""Tool runs of `tool_runs/2` (the tool-agnostic connector, design shape A): the server sends the
tool, its own SDK and the `request.json` that SDK reads, and each frozen input as a file set the
running connector reads by path and checks by digest; a result's outputs take the kinds the run
declared; a result naming an SDK this server does not send fails. Fictional data only."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ConnectorId, TurnId
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolValueOutput
from dmw.threads.protocol.tool_runs import (
    TOOL_RUNS_V2_FEATURE,
    ToolRun,
    file_set_line,
    tool_run_input_digest,
)
from dmw.threads.tool_runs.sdk_files import sdk_identity, shipped_lock
from tests.support import at
from tests.threads.frozen_scopes.test_source_inputs import _scope_thread
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, expand_tool, tool_step, use, workflow
from tests.threads.services.tool_turns.test_tool_turns import NO_USAGE, _entries, _start

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads import LoadedThread
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

EXPANDED: Final[JsonValue] = [
    {
        "unit": "u1",
        "text": "An invented entry.",
        "text_sha256": "sha256:" + "0" * 64,
        "source_map": [],
    }
]


def _runtime(run: ToolRun, *, sdk_digest: str | None = None) -> JsonValue:
    return {
        "runtime": run.runtime.value,
        "runtime_version": "24.3.0",
        "sdk_version": run.sdk.version,
        "sdk_digest": sdk_digest or str(sdk_identity(run.sdk.version, ".mjs")),
    }


async def _finish_run(
    socket: FakeConnectorSocket, start: object, outputs: dict[str, JsonValue], runtime: JsonValue
) -> None:
    turn_id = str(at(start, "turn_id"))
    socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
    message_id = socket.push(
        "turn.finished",
        {
            "turn_id": turn_id,
            "attempt": 1,
            "outcome": "completed",
            "run_report": {
                "runtime": runtime,
                "run_digest": at(start, "run", "run_digest"),
                "memoized": False,
                "outputs": {
                    name: {"value": value, "digest": jcs_digest(value)}
                    for name, value in outputs.items()
                },
                "usage": NO_USAGE,
            },
            "provider_contact": "none",
            "problem": None,
            "started_at": "2026-11-03T12:00:00.000Z",
            "finished_at": "2026-11-03T12:00:01.000Z",
        },
    )
    await socket.wait_for("turn.finished.ack", in_reply_to=message_id)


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
        assert welcome == [TOOL_RUNS_V2_FEATURE]
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        assert isinstance(start, dict)
        assert "tool" not in start, "a tool_runs/2 connector gets the run, not a tool turn"
        run = ToolRun.model_validate(at(start, "run"))
        assert at(start, "input_digest") == tool_run_input_digest(run)
        assert run.sdk.version == shipped_lock().current
        assert [file.name for file in run.sdk.files] == ["dmw-tool-sdk.mjs"]
        request = json.loads(run.request.text)
        assert request["format"] == "dmw-tool-request/2"
        assert request["tool"] == {"name": run.tool.name, "ref": run.tool.ref}
        assert run.file_sets == {}
        assert run.workspace_files == {}
        assert all(output.upload is None for output in run.outputs.values())
        await _finish_run(socket, start, {"expanded": EXPANDED}, _runtime(run))

    entries = await _entries(world, loaded)
    outputs = [e.payload for e in entries if isinstance(e.payload, StepOutputPayload)]
    assert [output.part for output in outputs] == ["expanded"]
    assert isinstance(outputs[0].output, ToolValueOutput)
    assert outputs[0].output.value == EXPANDED
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.runtime is not None
    assert finished.runtime.sdk_digest == sdk_identity(run.sdk.version, ".mjs")


async def test_a_result_naming_an_sdk_this_server_did_not_send_fails(world: World) -> None:
    loaded = await _expand_run(world)
    async with connected(world, features=[TOOL_RUNS_V2_FEATURE]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        run = ToolRun.model_validate(at(start, "run"))
        other = "sha256-jcs:" + "f" * 64
        await _finish_run(socket, start, {"expanded": EXPANDED}, _runtime(run, sdk_digest=other))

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
        run = ToolRun.model_validate(at(start, "run"))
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
        await _finish_run(socket, start, {"expanded": []}, _runtime(run))
        await asyncio.sleep(0.1)
        with pytest.raises(DmwError):
            await file_sets.page(turn_id, world.connector_id, "units", offset=0, limit=10)
