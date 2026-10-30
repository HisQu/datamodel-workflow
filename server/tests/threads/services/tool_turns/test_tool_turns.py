"""Tool turns (processes.md P-1, P-5 to P-7, P-3; build plan WP3, WP4): a fake connector
completes a tool turn whose outputs are recorded per output; a proposing tool step opens a
change set that appears in reviews; the built-in check step runs on the server and shows
the checks in the Thread; an unmerged tool is refused with a `problem` entry and nothing
runs; a connector without `tool_runs/1` never gets a tool turn. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.kernel.ids import TurnId
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import ProblemPayload
from dmw.threads.domain.tool_turn_entries import (
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import ChangeSetResult, StepOutputPayload, ToolValueOutput
from dmw.threads.protocol.tool_turns import (
    ToolModelIdentity,
    ToolRunRequest,
    tool_input_digest,
    tool_run_digest,
)
from tests.content.process.test_project_libraries import bindings_artifact, fictional_library
from tests.support import at, each
from tests.threads.hub_support import connected
from tests.threads.process_support import (
    TOOL_RUNS,
    Proposal,
    check_step,
    embedding_tool,
    expand_tool,
    guideline_tool,
    tool_step,
    use,
    workflow,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.refs import CollectionVersionRef
    from dmw.threads import LoadedThread, ThreadEntry
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

SDK: Final = {"runtime": "node", "runtime_version": "24.3.0", "sdk_version": "1.0.0"}
NO_USAGE: Final = {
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


def _value(kind: str, value: JsonValue) -> JsonValue:
    return {"kind": kind, "value": value, "digest": jcs_digest(value)}


FICTIONAL_MODEL: Final = ToolModelIdentity.model_validate(
    {
        "location": "local",
        "id": "example-org/fictional-embedder",
        "revision": "0123456789abcdef0123456789abcdef01234567",
        "dimension": 8,
    }
)


async def _finish(
    socket: FakeConnectorSocket,
    start: object,
    outputs: JsonValue,
    runtime: JsonValue = None,
) -> None:
    turn_id = str(at(start, "turn_id"))
    socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
    message_id = socket.push(
        "turn.finished",
        {
            "turn_id": turn_id,
            "attempt": 1,
            "outcome": "completed",
            "tool_run": {
                "runtime": runtime if runtime is not None else SDK,
                "run_digest": at(start, "tool", "run_digest"),
                "memoized": False,
                "outputs": outputs,
                "usage": NO_USAGE,
            },
            "provider_contact": "none",
            "problem": None,
            "started_at": "2026-10-20T09:00:00.000Z",
            "finished_at": "2026-10-20T09:00:01.000Z",
        },
    )
    await socket.wait_for("turn.finished.ack", in_reply_to=message_id)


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
        await _finish(
            socket,
            at(socket.of_type("turn.start")[0], "payload"),
            {"guideline": _value("item", bindings)},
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
        assert welcome == [TOOL_RUNS]
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        request = ToolRunRequest.model_validate(at(start, "tool"))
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
        assert at(start, "input_digest") == tool_input_digest(request)
        assert request.tool.ref == tool
        assert request.tool.text.startswith("// /// dmw-tool")
        assert request.parameters == {"case_sensitive": False}, "the declared default"
        units = request.inputs["units"]
        assert "Ortwin Fabelmann" in str(units.value)
        assert units.digest == jcs_digest(units.value)

        expanded: JsonValue = [
            {
                "unit": str(world.document),
                "text": "Ortwin Fabelmann, expanded.",
                "text_sha256": "sha256:" + "1" * 64,
                "source_map": [],
            }
        ]
        await _finish(socket, start, {"expanded": _value("text_units", expanded)})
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
        await _finish(
            socket,
            at(socket.of_type("turn.start")[0], "payload"),
            {"guideline": _value("item", guideline)},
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


async def test_a_connector_without_tool_runs_fails_the_turn_without_running_it(
    world: World,
) -> None:
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("expand", step)]))
    loaded = await _start(world, pipeline, await proposal.merge())

    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await asyncio.sleep(0.5)
        assert socket.of_type("turn.start") == []

    entries = await _entries(world, loaded)
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome.value == "failed"
    assert finished.problem is not None
    assert finished.problem.code == "tool_runtime_unavailable"
    turn = await world.threads.storage.turns.find(TurnId.parse(finished.turn_id))
    assert turn is not None
    assert turn.state.is_final


async def _embedding_thread(world: World, location: str) -> LoadedThread:
    proposal = Proposal(world)
    tool = await proposal.add(embedding_tool(location))
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("embed", step)]))
    return await _start(world, pipeline, await proposal.merge())


async def test_an_embedding_tool_with_a_local_model_runs_and_its_model_is_recorded(
    world: World,
) -> None:
    """vector-search.md V-4: no route, no key, no provider; the model identity is in the
    run, its digest (the memo key) and the recorded runtime."""
    loaded = await _embedding_thread(world, "local")

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        request = ToolRunRequest.model_validate(at(start, "tool"))
        assert request.model_use.value == "embedding"
        assert request.model == FICTIONAL_MODEL
        assert at(start, "route") == {"kind": "tool_runtime", "runtime": "node"}
        input_digests = {name: value.digest for name, value in request.inputs.items()}
        assert request.run_digest == tool_run_digest(
            request.tool.ref, "node", request.parameters, input_digests, model=FICTIONAL_MODEL
        )
        assert request.run_digest != tool_run_digest(
            request.tool.ref, "node", request.parameters, input_digests, model=None
        ), "another model (or none) never shares the memo entry"
        await _finish(
            socket,
            start,
            {"expanded": _value("text_units", [])},
            runtime={**SDK, "model": FICTIONAL_MODEL.model_dump(mode="json")},
        )
        await asyncio.sleep(0.2)

    entries = await _entries(world, loaded)
    requested = next(e.payload for e in entries if isinstance(e.payload, ToolTurnRequestedPayload))
    assert requested.run.model == FICTIONAL_MODEL
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome.value == "completed"
    assert finished.provider_contact.value == "none"
    assert finished.runtime is not None
    assert finished.runtime.model == FICTIONAL_MODEL


async def test_a_run_reported_with_another_model_fails(world: World) -> None:
    loaded = await _embedding_thread(world, "local")

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        other = FICTIONAL_MODEL.model_copy(update={"revision": "f" * 40})
        await _finish(
            socket,
            start,
            {"expanded": _value("text_units", [])},
            runtime={**SDK, "model": other.model_dump(mode="json")},
        )
        await asyncio.sleep(0.2)

    entries = await _entries(world, loaded)
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome.value == "failed"
    assert finished.problem is not None
    assert finished.problem.code == "tool_failed"
    assert not any(isinstance(e.payload, StepOutputPayload) for e in entries)


async def test_an_embedding_tool_over_an_api_is_refused_and_nothing_runs(world: World) -> None:
    """Embeddings over an API wait for GTA (ADR-0020)."""
    loaded = await _embedding_thread(world, "api")

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await asyncio.sleep(0.5)
        assert socket.of_type("turn.start") == []

    problems = [
        e.payload for e in await _entries(world, loaded) if isinstance(e.payload, ProblemPayload)
    ]
    assert [problem.problem.code for problem in problems] == ["tool_runtime_unavailable"]
    assert problems[0].concerns.step_key == "embed"


def _assert_check_line(payload: ToolTurnFinishedPayload) -> None:
    assert payload.summary is not None
    assert payload.summary.en.startswith("Ran the checks → ")
    assert payload.summary.de.startswith("Prüfungen ausgeführt → ")
