"""Input values on a requested step run (ADR-0032 D7; built provisionally, awaiting
acceptance): a value fills the slot its placeholder reads, so the connector's prompt holds
it, and the `turn_requested` entry freezes it (T-4); a value the step declares no input for
is refused as a field problem; an `item` value given as a version reference reaches the turn
as the item itself, read by the server (F38). Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import ArtifactContent, PromptContent, StepContent, ValueSource
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from tests.support import at, each
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

NOTE: Final = "Valdoria's register lists each fictional harbour once."


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _note_step(prompt: str, *, accepts: tuple[str, ...] = ("text",)) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "agent",
                "name": "Comment on a note",
                "description": "Comments on a note a participant gives.",
                "prompt": prompt,
                "placeholders": {"note": {"source": "input", "input": "note"}},
                "inputs": {"note": {"accepts": list(accepts), "required": False}},
                "skills": [],
                "tools": {"dmw": [], "item_tools": [], "skill_servers": []},
                "output": {"kind": "text"},
                "session": {"mode": "isolated"},
                "context_compaction": {"method": "none", "version": 1, "parameters": {}},
                "requirements": [{"capability": "text", "equals": True}],
                "limits": None,
            },
        }
    )


async def _started(
    world: World,
    values: dict[str, JsonValue] | None = None,
    *,
    accepts: tuple[str, ...] = ("text",),
) -> tuple[LoadedThread, str]:
    """The Thread, started with `values` for its steps, and a fictional Markdown artifact
    its content version holds."""
    proposal = Proposal(world)
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Comment", text="Comment on this note: {note}")
    )
    artifact = await proposal.add(
        ArtifactContent.model_validate(
            {
                "kind": "artifact",
                "name": "Valdoria harbour notes",
                "media_type": "text/markdown",
                "schema": "markdown",
                "derived_from": [],
                "content": NOTE,
            }
        )
    )
    step = await proposal.add(_note_step(prompt, accepts=accepts))
    pipeline = await proposal.add(workflow([use("comment", step, start="on_request")]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Comment on a fictional note",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
        input_values=values,
    )
    return loaded, artifact


async def test_a_value_fills_its_slot_and_is_frozen_with_the_turn(world: World) -> None:
    loaded, _ = await _started(world)
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        with pytest.raises(DmwError) as refused:
            await world.threads.conversation.request_turn(
                thread_id,
                turn_kind=TurnKind.STEP,
                step_key="comment",
                step=None,
                input_entries={},
                input_values={"colour": "blue"},
                client_key="run-unknown",
                actor=world.host,
            )
        assert refused.value.code is ErrorCode.INVALID_VALUE
        assert refused.value.details["field"] == "input_values.colour"
        assert refused.value.details["rule"] == "unknown_input"

        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="comment",
            step=None,
            input_entries={},
            input_values={"note": NOTE},
            client_key="run-note",
            actor=world.host,
        )
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        assert any(NOTE in str(block) for block in each(start, "input"))

    path = (await world.threads.runner.load(thread_id)).path
    (requested,) = [
        entry.payload for entry in path if isinstance(entry.payload, TurnRequestedPayload)
    ]
    assert requested.input_values == {"note": NOTE}


async def test_an_item_reference_reaches_the_turn_as_the_item_the_server_read(
    world: World,
) -> None:
    loaded, artifact = await _started(world, accepts=("item",))
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        with pytest.raises(DmwError) as elsewhere:
            await world.threads.conversation.request_turn(
                thread_id,
                turn_kind=TurnKind.STEP,
                step_key="comment",
                step=None,
                input_entries={},
                input_values={"note": f"{ItemId.generate()}@{'c' * 40}"},
                client_key="run-elsewhere",
                actor=world.host,
            )
        assert elsewhere.value.code is ErrorCode.RESOURCE_NOT_FOUND

        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="comment",
            step=None,
            input_entries={},
            input_values={"note": artifact},
            client_key="run-item",
            actor=world.host,
        )
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        prompt = str(each(start, "input")[0])
        assert "Valdoria harbour notes" in prompt
        assert artifact in prompt

    path = (await world.threads.runner.load(thread_id)).path
    (requested,) = [
        entry.payload for entry in path if isinstance(entry.payload, TurnRequestedPayload)
    ]
    item = requested.input_values["note"]
    assert isinstance(item, dict)
    assert (item["ref"], item["kind"]) == (artifact, "artifact")


async def test_text_that_looks_like_a_reference_stays_text_where_text_fits(world: World) -> None:
    loaded, artifact = await _started(world, accepts=("text", "item"))
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="comment",
            step=None,
            input_entries={},
            input_values={"note": artifact},
            client_key="run-text",
            actor=world.host,
        )
        await socket.wait_for("turn.start")

    path = (await world.threads.runner.load(thread_id)).path
    (requested,) = [
        entry.payload for entry in path if isinstance(entry.payload, TurnRequestedPayload)
    ]
    assert requested.input_values == {"note": artifact}


async def test_a_value_the_start_gives_a_step_reaches_it_when_it_runs(world: World) -> None:
    """Johannes, 27 Oct, point 8 (built provisionally under ADR-0032, awaiting acceptance):
    the person fills a step's input once, at the start, by destination; the step's plan
    shows it and its run takes it. A destination that names no step input is refused."""
    with pytest.raises(DmwError) as refused:
        await _started(world, {"comment.colour": "blue"})
    assert refused.value.details["rule"] == "unknown_input"

    loaded, _ = await _started(world, {"comment.note": NOTE})
    thread_id = loaded.thread.thread_id
    (planned,) = await world.threads.reads.step_plans(thread_id)
    plan = planned.plan
    (note,) = plan.inputs
    assert (note.source, note.value) == (ValueSource.RUN_VALUE, NOTE)
    assert plan.ready
    assert plan.prompt == "Comment on this note: {note}", "the prewritten prompt is shown (F56)"
    (drafted,) = await world.threads.reads.step_plans(
        thread_id, step_key="comment", values={"note": "A changed fictional note."}
    )
    assert drafted.plan.inputs[0].value == "A changed fictional note."

    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="comment",
            step=None,
            input_entries={},
            client_key="run-from-start",
            actor=world.host,
        )
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        assert any(NOTE in str(block) for block in each(start, "input"))


async def test_a_start_is_prepared_only_on_the_projects_own_content(world: World) -> None:
    """A preparation reads the content the bindings name: only the project's own."""
    loaded, _ = await _started(world)
    workflow = VersionRef.parse(str(loaded.view.workflow))
    prepared = await world.threads.starts.prepare_start(
        world.project_id, workflow, loaded.view.bindings, {"comment.note": NOTE}, reader=world.host
    )
    assert [(item.step_key, item.destination) for item in prepared.asked] == [
        ("comment", "comment.note")
    ]

    _, _, commit = loaded.view.bindings.content_version.partition("@")
    elsewhere = loaded.view.bindings.model_copy(
        update={"content_version": f"{ItemId.generate()}@{commit}"}
    )
    with pytest.raises(DmwError) as refused:
        await world.threads.starts.prepare_start(
            world.project_id, workflow, elsewhere, {}, reader=world.host
        )
    assert refused.value.details["field"] == "bindings.content_version"
