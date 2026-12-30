"""Tool turns (processes.md P-1, P-5 to P-7, P-3; build plan WP3, WP4): a fake connector
completes a tool turn whose outputs are recorded per output; a proposing tool step opens a
change set that appears in reviews; the built-in check step runs on the server and shows
the checks in the Thread; an unmerged tool is refused with a `problem` entry and nothing
runs; a connector without `tool_runs/2`, as 0.1.6 is, never gets a tool turn (decision O-1).
Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.ids import TurnId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import ProblemPayload
from dmw.threads.domain.tool_turn_entries import (
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import ChangeSetResult, StepOutputPayload, ToolValueOutput
from dmw.threads.protocol.tool_runs import tool_run_input_digest
from dmw.threads.public.change_set_origins import producing_entry
from tests.content.process.test_project_libraries import bindings_artifact, fictional_library
from tests.support import at, each
from tests.threads.hub_support import connected
from tests.threads.process_support import (
    TOOL_RUNS,
    Proposal,
    check_step,
    expand_tool,
    guideline_tool,
    tool_step,
    use,
    workflow,
)
from tests.threads.tool_run_support import finish_run, request_of, run_of
from tests.threads.waiting import wait_for_item

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.refs import CollectionVersionRef
    from dmw.threads import LoadedThread, ThreadEntry
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _start(
    world: World, workflow_reference: str, version: CollectionVersionRef
) -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Run the fictional tools",
        workflow=VersionRef.parse(workflow_reference),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )


async def _entries(world: World, loaded: LoadedThread) -> list[ThreadEntry]:
    return list(await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200))


async def test_a_reviewed_tool_step_cannot_pin_a_library_module_a_refuses(world: World) -> None:
    """A tool acts with its host's rights (JD-2): when its output would pin a library that
    module A refuses for the host, no change set opens and the turn records the refusal."""
    library, version, _step, _flow = await fictional_library(world.content)
    world.pins.refused.add(library)
    proposal = Proposal(world)
    tool = await proposal.add(guideline_tool())
    render = await proposal.add(
        tool_step(
            tool,
            propose={
                "output": "guideline",
                "as": {"kind": "artifact", "item": "new", "name": "Fictional bindings"},
                "title": "Pin the fictional library",
            },
        )
    )
    pipeline = await proposal.add(workflow([use("render", render)]))
    loaded = await _start(world, pipeline, await proposal.merge())
    bindings: JsonValue = {
        "ref": None,
        "kind": "artifact",
        "content": bindings_artifact(
            ModuleKind.PROJECT, libraries={str(library): str(version)}
        ).model_dump(mode="json", by_alias=True),
    }

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        await finish_run(
            socket, at(socket.of_type("turn.start")[0], "payload"), {"guideline": bindings}
        )

    finished = [
        e.payload
        for e in await _entries(world, loaded)
        if isinstance(e.payload, ToolTurnFinishedPayload)
    ]
    listed = await world.content.project_change_sets.list_change_sets(
        world.project_id, state=None, limit=50
    )
    assert world.pins.asked == [(world.project_id, world.host, frozenset({library}))]
    assert [payload.problem.code for payload in finished if payload.problem] == [
        "permission_denied"
    ]
    assert all(view.title != "Pin the fictional library" for view in listed)


async def test_a_fake_connector_completes_a_tool_turn_and_each_output_is_recorded(
    world: World,
) -> None:
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("expand", step)]))
    version = await proposal.merge()
    loaded = await _start(world, pipeline, version)

    async with connected(world, features=[TOOL_RUNS]) as socket:
        welcome = at(socket.of_type("connection.welcome")[0], "payload", "features")
        assert isinstance(welcome, list)
        assert TOOL_RUNS in welcome
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        run = run_of(start)
        request = request_of(start)
        assert at(start, "route") == {"kind": "tool_runtime", "runtime": "node"}
        # Who wrote and reviewed the version, for the PC owner's consent (security H-1):
        # this test merges without an approval, so nobody reviewed it.
        assert at(start, "provenance") == {
            "author": f"Fictional user {str(world.host)[-4:]}",
            "reviewers": [],
        }
        assert isinstance(start, dict)
        assert "library" not in start, "the project's own tool comes from no library"
        assert at(start, "step_key") == "expand"
        assert at(start, "input_digest") == tool_run_input_digest(run)
        assert run.tool.ref == tool
        assert run.tool.text.startswith("// /// dmw-tool")
        assert at(request, "parameters") == {"case_sensitive": False}, "the declared default"
        assert "Ortwin Fabelmann" in str(at(request, "inputs", "units", "value"))

        expanded: JsonValue = [
            {
                "unit": str(world.document),
                "text": "Ortwin Fabelmann, expanded.",
                "text_sha256": "sha256:" + "1" * 64,
                "source_map": [],
            }
        ]
        await finish_run(socket, start, {"expanded": expanded})
        await asyncio.sleep(0.2)

    entries = await _entries(world, loaded)
    requested = next(e.payload for e in entries if isinstance(e.payload, ToolTurnRequestedPayload))
    assert requested.versions_used.tool == tool
    assert requested.versions_used.inputs[0].references_read == (str(world.document),)
    outputs = [e.payload for e in entries if isinstance(e.payload, StepOutputPayload)]
    assert [output.part for output in outputs] == ["expanded"]
    assert isinstance(outputs[0].output, ToolValueOutput)
    assert outputs[0].output.value == expanded
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome.value == "completed"
    assert finished.runtime is not None
    assert finished.runtime.version == "24.3.0"
    reloaded = await world.threads.runner.load(loaded.thread.thread_id)
    assert reloaded.view.workflow_completed


async def test_a_proposal_appears_in_reviews_and_the_check_step_reports_the_checks(
    world: World,
) -> None:
    proposal = Proposal(world)
    tool = await proposal.add(guideline_tool())
    render = await proposal.add(
        tool_step(
            tool,
            propose={
                "output": "guideline",
                "as": {"kind": "artifact", "item": "new", "name": "Fictional guideline"},
                "title": "Render the fictional guideline",
            },
        )
    )
    check = await proposal.add(check_step())
    pipeline = await proposal.add(
        workflow(
            [
                use("render", render),
                use("check", check, {"change_set": {"from_step": "render", "part": "result"}}),
            ]
        )
    )
    version = await proposal.merge()
    loaded = await _start(world, pipeline, version)
    guideline: JsonValue = {
        "ref": None,
        "kind": "artifact",
        "content": {
            "kind": "artifact",
            "name": "Fictional guideline",
            "media_type": "text/markdown",
            "schema": "markdown",
            "derived_from": [],
            "content": "# Guideline\n\nMark every fictional person.\n",
        },
    }

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        await finish_run(
            socket, at(socket.of_type("turn.start")[0], "payload"), {"guideline": guideline}
        )
        await asyncio.sleep(0.5)

    entries = await _entries(world, loaded)
    outputs = {
        (e.payload.part, e.number): e.payload.output
        for e in entries
        if isinstance(e.payload, StepOutputPayload)
    }
    change_sets = [output for output in outputs.values() if isinstance(output, ChangeSetResult)]
    assert len(change_sets) == 1
    listed = await world.content.project_change_sets.list_change_sets(
        world.project_id, state=None, limit=50
    )
    opened = next(
        view for view in listed if str(view.change_set_id) == change_sets[0].change_set_id
    )
    assert opened.title == "Render the fictional guideline"
    assert opened.origin is not None
    value_entry = next(n for (part, n) in outputs if part == "guideline")
    assert [ref.entry_number for ref in opened.origin.thread_entries] == [value_entry]
    assert producing_entry(opened, ProjectItemKind.ARTIFACT) == opened.origin.thread_entries[0]
    view = await world.content.project_change_sets.change_set_view(opened.change_set_id)
    (artifact,) = (item for item in view.diff.items if item.kind.value == "artifact")
    assert artifact.new is not None
    stored = await world.content.process_items.open_artifact(artifact.new)
    assert stored.derived_from[0] == str(version), "bound to the content version it read"
    assert await world.content.process_items.merged_change_set_of(artifact.new) is None
    await world.content.change_sets.merge_change_set(
        opened.change_set_id, reviewed_head=view.diff.head, actor=world.host, reason="Fine."
    )
    made_by = await world.content.process_items.merged_change_set_of(artifact.new)
    assert made_by is not None
    assert made_by.change_set_id == opened.change_set_id
    assert made_by.origin is not None
    assert made_by.origin.thread_entries[0].thread_id == loaded.thread.thread_id
    latest = await world.content.project_content.latest_version(world.project_id)
    assert await world.content.process_items.find_item(latest, artifact.new.item_id) == artifact.new

    reports = [
        output
        for output in outputs.values()
        if isinstance(output, ToolValueOutput) and output.value_kind.value == "check_report"
    ]
    assert len(reports) == 1, "the built-in check step ran on the server"
    check_results = [
        entry.payload
        for entry in await _entries(world, loaded)
        if isinstance(entry.payload, ToolTurnFinishedPayload) and entry.payload.summary is not None
    ]
    assert len(check_results) == 1
    _assert_check_line(check_results[0])

    report = reports[0].value
    assert isinstance(report, dict)
    assert report["change_set_id"] == change_sets[0].change_set_id
    kinds = {str(at(result, "kind")) for result in each(report, "results")}
    assert {"consistency", "unsatisfiable_classes"} <= kinds
    reloaded = await world.threads.runner.load(loaded.thread.thread_id)
    assert reloaded.view.workflow_completed


async def test_a_tool_only_in_an_open_change_set_is_refused_and_nothing_runs(
    world: World,
) -> None:
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("expand", step)]))
    version = await world.content.project_content.latest_version(world.project_id)
    loaded = await _start(world, pipeline, version)

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await asyncio.sleep(0.5)
        assert socket.of_type("turn.start") == []

    problems = [
        e.payload for e in await _entries(world, loaded) if isinstance(e.payload, ProblemPayload)
    ]
    assert [problem.problem.code for problem in problems] == ["tool_not_reviewed"]
    assert problems[0].concerns.step_key == "expand"


async def test_a_connector_of_tool_runs_1_gets_no_tool_turn_and_is_told_to_update(
    world: World,
) -> None:
    """Decision O-1: from this server on, a connector that lists only `tool_runs/1` (0.1.6)
    gets the existing "update the connector" refusal for tool turns, naming `tool_runs/2`."""
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("expand", step)]))
    loaded = await _start(world, pipeline, await proposal.merge())

    async with connected(world, features=["tool_runs/1"]) as socket:
        welcome = at(socket.of_type("connection.welcome")[0], "payload", "features")
        assert isinstance(welcome, list)
        assert not [feature for feature in welcome if str(feature).startswith("tool_runs/")], (
            "the server no longer speaks tool_runs/1"
        )
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        refused = await wait_for_item(
            lambda: _entries(world, loaded),
            lambda entry: isinstance(entry.payload, ToolTurnFinishedPayload),
            "the refused tool turn's finish",
        )
        assert socket.of_type("turn.start") == []

    finished = refused.payload
    assert isinstance(finished, ToolTurnFinishedPayload)
    assert finished.outcome.value == "failed"
    assert finished.problem is not None
    assert finished.problem.code == "tool_runtime_unavailable"
    assert finished.problem.details["reason"] == "connector_outdated"
    assert finished.problem.details["feature"] == "tool_runs/2"
    assert finished.problem.details["connector_id"] == str(world.connector_id)
    turn = await world.threads.storage.turns.find(TurnId.parse(finished.turn_id))
    assert turn is not None
    assert turn.state.is_final


def _assert_check_line(payload: ToolTurnFinishedPayload) -> None:
    assert payload.summary is not None
    assert (payload.summary.en, payload.summary.de) == ("Passed", "Bestanden")
