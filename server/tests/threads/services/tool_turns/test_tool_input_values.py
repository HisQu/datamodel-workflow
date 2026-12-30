"""A tool run's inputs reach the tool as the turn recorded them (processes.md P-6): an input a
selector froze goes as its file set, any other value goes as it is. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock

import pytest

from dmw.content.git_host.source_versions import SourceVersionReads
from dmw.content.process.tools import parse_tool
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from dmw.threads.frozen_scopes import file_sets as file_sets_module
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, use, workflow
from tests.threads.services.tool_turns.test_tool_turns import _start
from tests.threads.tool_run_support import request_of, run_of

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

DIGEST = "sha256:" + "0" * 64


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _value(world: World, form: str) -> dict[str, JsonValue]:
    version = world.bindings.content_version
    if form == "dmw-source-scope/1":
        return {
            "format": form,
            "scope": {"corpus": "bound"},
            "scope_digest": DIGEST,
            "unit_count": 1,
            "content_version": version,
            "corpus_version": world.bindings.corpus_version,
            "rendering_version": 1,
        }
    return {
        "format": form,
        "source": version,
        "commit": version.split("@")[1],
        "tree": "0" * 40,
        "commit_object": "",
        "paths": ["notes.txt"],
        "entry_count": 1,
        "selected_count": 1,
        "selected_bytes": 1,
        "listing_digest": DIGEST,
    }


@pytest.mark.parametrize("form", ["dmw-source-version/1", "dmw-source-scope/1"])
async def test_a_persons_value_reaches_the_tool_as_given(
    world: World, monkeypatch: pytest.MonkeyPatch, form: str
) -> None:
    proposal = Proposal(world)
    accepting = TOOL_FILE.replace('accepts = ["text_units"]', 'accepts = ["instance_data"]')
    tool = await proposal.add(parse_tool(accepting.encode()).content)
    given_input: JsonValue = {"units": {"source": "input", "input": "data"}}
    slots: JsonValue = {"data": {"accepts": ["instance_data"], "required": True}}
    step = await proposal.add(tool_step(tool, inputs=given_input, input_slots=slots))
    pipeline = await proposal.add(workflow([use("expand", step, start="on_request")]))
    loaded = await _start(world, pipeline, await proposal.merge())
    no_read = AssertionError("a person's value opened a source")
    monkeypatch.setattr(SourceVersionReads, "tree", AsyncMock(side_effect=no_read))
    monkeypatch.setattr(file_sets_module, "open_manifest", Mock(side_effect=no_read))
    value = _value(world, form)

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await world.threads.conversation.request_turn(
            loaded.thread.thread_id,
            turn_kind=TurnKind.STEP,
            step_key=None,
            step=None,
            input_entries={},
            client_key="run-the-tool",
            actor=world.host,
            tool=VersionRef.parse(tool),
            parameters={},
            input_values={"units": value},
        )
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")

    assert at(request_of(start), "inputs", "units") == {"value": value}
    assert run_of(start).file_sets == {}
