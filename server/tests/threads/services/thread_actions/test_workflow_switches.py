"""Spec: F126 (ADR-0040), end to end in module C
over a disposable MongoDB. At any step a Thread shows what its steps made so far and the
Workflows compatible with it, each with the output it would carry; the host switches in the
same Thread; the Workflow switched to starts nothing by itself, and its step reads the
carried output when it runs. A waiting request is withdrawn; a batch item's Thread is
refused (D3). Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import (
    StepContent,
    TypeRef,
    ValueKind,
    WorkflowInputDeclaration,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads import SwitchRefusal, TurnKind
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import StepOutputPayload, TurnRequestedPayload
from dmw.threads.domain.workflow_event_entries import (
    CarriedOutput,
    WorkflowEventKind,
    WorkflowEventPayload,
)
from dmw.threads.services.turns.outlines import OutlineReader
from tests.threads import batch_support
from tests.threads.batch_support import planned_batch, settle, with_entries
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.services.turns.test_lifecycle_runs import DEPRECATED, RETIRED

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads import LoadedThread
    from dmw.threads.domain.entries import ThreadEntry
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def _human_step(name: str, inputs: dict[str, object]) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": name,
                "description": "",
                "instructions": "Write a few words.",
                "inputs": inputs,
                "response": {"kind": "text"},
            },
        }
    )


def _exposed(name: str, kind: ValueKind, destination: str) -> WorkflowInputDeclaration:
    """A required step input the Workflow exposes, so it is valid unwired (W-7)."""
    return WorkflowInputDeclaration(
        name=name,
        accepts=(TypeRef.of_stored(kind),),
        required=True,
        label=name.capitalize(),
        description="",
        destination=destination,
    )


async def _workflows(world: World) -> tuple[str, str, str, str]:
    """Draft notes (makes text), Review notes (takes text), Label passages (takes annotations
    only), merged; and the content version they are in."""
    proposal = Proposal(world)
    write = await proposal.add(_human_step("Write notes", {}))
    read = await proposal.add(
        _human_step("Review notes", {"notes": {"accepts": ["text"], "required": True}})
    )
    label = await proposal.add(
        _human_step("Label passages", {"labels": {"accepts": ["annotations"], "required": True}})
    )
    drafting = await proposal.add(
        workflow([use("write", write, start="on_request")]).model_copy(
            update={"name": "Draft notes"}
        )
    )
    reviewing = await proposal.add(
        workflow([use("review", read, start="on_request")]).model_copy(
            update={
                "name": "Review notes",
                "declared_inputs": (_exposed("notes", ValueKind.TEXT, "review.notes"),),
            }
        )
    )
    labelling = await proposal.add(
        workflow([use("label", label, start="on_request")]).model_copy(
            update={
                "name": "Label passages",
                "declared_inputs": (_exposed("labels", ValueKind.ANNOTATIONS, "label.labels"),),
            }
        )
    )
    version = await proposal.merge()
    return drafting, reviewing, labelling, str(version)


async def _started(world: World, drafting: str, version: str) -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Fictional notes",
        workflow=VersionRef.parse(drafting),
        bindings=world.bindings.model_copy(update={"content_version": version}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )


async def _asked(world: World, thread_id: ThreadId, step_key: str) -> int:
    """The request of the person step `step_key`: the one waiting, which the runner asks at a
    start, else one the host asks for."""
    waiting = (await world.threads.runner.load(thread_id)).view.open_human_step
    if waiting is not None and waiting.step_key == step_key:
        return waiting.request_entry
    await world.threads.conversation.request_turn(
        thread_id,
        turn_kind=TurnKind.STEP,
        step_key=step_key,
        step=None,
        input_entries={},
        input_values={},
        client_key=f"ask-{step_key}",
        actor=world.host,
    )
    view = (await world.threads.runner.load(thread_id)).view
    assert view.open_human_step is not None
    return view.open_human_step.request_entry


async def test_a_thread_switches_to_a_compatible_workflow_that_reads_the_output_carried(
    processes_world: World,
) -> None:
    world = processes_world
    drafting, reviewing, labelling, version = await _workflows(world)
    thread_id = (await _started(world, drafting, version)).thread.thread_id
    request = await _asked(world, thread_id, "write")
    answer = await world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=request,
        comment="Three fictional notes",
        choice=None,
        result=None,
        client_key="notes",
        actor=world.host,
    )

    options = await world.threads.switches.options(thread_id, workflow=None, carried={}, values={})

    assert options.refused is None
    (made,) = options.made
    assert (made.made.step_key, made.step_name, made.made.part, made.made.output.entry) == (
        "write",
        "Write notes",
        "comment",
        answer.number,
    )
    # WD-4 L-1b: C's summary, the run graph's, never a rendering.
    assert (made.value.text, made.value.count, made.value.entry) == (
        "Three fictional notes",
        None,
        answer.number,
    )
    offered = {str(item.entry.reference): item for item in options.preparation.workflows}
    assert reviewing in offered
    assert labelling not in offered, "its first step takes no output made so far"
    assert drafting not in offered, "the Workflow followed now is not a switch"
    assert [(item.destination, item.output) for item in offered[reviewing].carried] == [
        ("review.notes", 0)
    ]

    last = (await world.threads.runner.load(thread_id)).view.last_number
    switched = await world.threads.switches.switch(
        thread_id,
        workflow=VersionRef.parse(reviewing),
        carried={},
        values={},
        expected_last_entry=last,
        actor=world.host,
    )

    assert isinstance(switched.payload, WorkflowEventPayload)
    assert switched.payload.from_workflow == drafting
    assert switched.payload.after_step == "write"
    assert switched.payload.carried == (
        CarriedOutput(destination="review.notes", entry=answer.number, part="comment"),
    )
    view = (await world.threads.runner.load(thread_id)).view
    assert view.workflow == reviewing
    assert view.step_progress["review"].state is StepProgressState.DUE
    assert view.open_human_step is None, "nothing runs by itself"

    await _asked(world, thread_id, "review")
    path = (await world.threads.runner.load(thread_id)).path
    (asked,) = [
        entry.payload
        for entry in path
        if isinstance(entry.payload, HumanStepRequestedPayload)
        and entry.payload.step_key == "review"
    ]
    (notes,) = asked.inputs
    assert (notes.slot, notes.text, notes.from_entry, notes.part) == (
        "notes",
        "Three fictional notes",
        answer.number,
        "comment",
    )


async def test_the_first_steps_input_is_given_at_the_switch_which_withdraws_a_waiting_request(
    processes_world: World,
) -> None:
    """Nothing was made yet, so nothing is carried: the first step's notes are given at the
    switch (ADR-0040 D5), and without them the switch writes nothing."""
    world = processes_world
    drafting, reviewing, _, version = await _workflows(world)
    thread_id = (await _started(world, drafting, version)).thread.thread_id
    waiting = await _asked(world, thread_id, "write")
    last = (await world.threads.runner.load(thread_id)).view.last_number

    async def switch(values: dict[str, JsonValue]) -> ThreadEntry:
        return await world.threads.switches.switch(
            thread_id,
            workflow=VersionRef.parse(reviewing),
            carried={},
            values=values,
            expected_last_entry=last,
            actor=world.host,
        )

    with pytest.raises(DmwError) as missing:
        await switch({})
    assert missing.value.code is ErrorCode.INVALID_VALUE
    assert missing.value.details["field"] == "input_values.review.notes"
    assert (await world.threads.runner.load(thread_id)).view.last_number == last

    switched = await switch({"notes": "Notes typed at the switch"})

    assert isinstance(switched.payload, WorkflowEventPayload)
    assert switched.payload.supersedes == waiting
    assert switched.payload.carried == ()
    assert switched.payload.input_values == {"review.notes": "Notes typed at the switch"}
    view = (await world.threads.runner.load(thread_id)).view
    assert view.open_human_step is None
    assert waiting in view.superseded_requests


async def test_a_retired_workflow_is_neither_offered_nor_switched_to(
    processes_world: World,
) -> None:
    """Switching to follow a Workflow is new work, as a fork is (PG-6, SOT-03b):
    once the one the options offered is retired, they don't list it and a switch is refused."""
    world = processes_world
    drafting, reviewing, _, version = await _workflows(world)
    thread_id = (await _started(world, drafting, version)).thread.thread_id
    await world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=await _asked(world, thread_id, "write"),
        comment="Fictional notes",
        choice=None,
        result=None,
        client_key="notes",
        actor=world.host,
    )
    content = await world.content.process_items.open_workflow(VersionRef.parse(reviewing))
    retiring = Proposal(world)
    for lifecycle in (DEPRECATED, RETIRED):
        ended = content.model_copy(update={"lifecycle": lifecycle})
        await retiring.replace(VersionRef.parse(reviewing).item_id, ended)
    await retiring.merge()

    options = await world.threads.switches.options(thread_id, workflow=None, carried={}, values={})
    assert reviewing not in {str(item.entry.reference) for item in options.preparation.workflows}
    with pytest.raises(DmwError) as refused:
        await world.threads.switches.switch(
            thread_id,
            workflow=VersionRef.parse(reviewing),
            carried={},
            values={},
            expected_last_entry=(await world.threads.runner.load(thread_id)).view.last_number,
            actor=world.host,
        )
    assert refused.value.code is ErrorCode.ITEM_RETIRED


async def test_a_batch_items_thread_keeps_its_batchs_workflow(world: World) -> None:
    version = await with_entries(world, 1)
    async with connected(world) as socket:
        batch = await planned_batch(world, version, concurrency=1)
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=1)
        await settle(world, socket)
        item = next(
            item
            for item in await world.threads.batches.storage.items.all_of(batch.batch_id)
            if item.thread_id is not None
        )
        assert item.thread_id is not None

        options = await world.threads.switches.options(
            item.thread_id, workflow=None, carried={}, values={}
        )
        assert options.refused is SwitchRefusal.BATCH_ITEM
        with pytest.raises(DmwError) as refused:
            await world.threads.switches.switch(
                item.thread_id,
                workflow=world.workflow,
                carried={},
                values={},
                expected_last_entry=(
                    await world.threads.runner.load(item.thread_id)
                ).view.last_number,
                actor=world.host,
            )
    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["rule"] == "batch_item"


async def test_the_workflow_at_an_entry_is_the_one_followed_there(processes_world: World) -> None:
    """Spec: processes.md, "made by": a Run that drafted, then switched to reviewing and left it,
    followed each at its own entries, and none after leaving. A fork answers for the entries it
    inherits and for its own; an entry no Run has, or a free Run's, is left out. So are an entry
    lost from a damaged log and those after it: the lost one may have changed the Workflow."""
    world = processes_world
    threads, host = world.threads, world.host
    drafting, reviewing, _labelling, version = await _workflows(world)
    thread_id = (await _started(world, drafting, version)).thread.thread_id
    answer = await threads.conversation.record_human_input(
        thread_id,
        answers_entry=await _asked(world, thread_id, "write"),
        comment="Three fictional notes",
        choice=None,
        result=None,
        client_key="notes",
        actor=host,
    )
    last = (await threads.runner.load(thread_id)).view.last_number
    switched = await threads.switches.switch(
        thread_id,
        workflow=VersionRef.parse(reviewing),
        carried={},
        values={},
        expected_last_entry=last,
        actor=host,
    )
    left = await threads.hosting.workflow_action(
        thread_id,
        event=WorkflowEventKind.LEFT,
        step_key=None,
        expected_last_entry=switched.number,
        actor=host,
    )
    fork = await threads.starts.fork(
        thread_id,
        project_id=world.project_id,
        at_entry=answer.number,
        title="Fictional fork",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=host,
        client_key="fork",
    )
    free = await threads.starts.start(
        project_id=world.project_id,
        title="Fictional talk",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=host,
        client_key="free",
    )
    forked = fork.thread.thread_id
    expected = {
        ThreadEntryRef(thread_id, 1): drafting,
        ThreadEntryRef(thread_id, answer.number): drafting,
        ThreadEntryRef(thread_id, switched.number): reviewing,
        ThreadEntryRef(forked, 1): drafting,
        ThreadEntryRef(forked, answer.number + 1): drafting,
    }
    without = [
        ThreadEntryRef(thread_id, left.number),
        ThreadEntryRef(thread_id, 999),
        ThreadEntryRef(free.thread.thread_id, 1),
        ThreadEntryRef(ThreadId.generate(), 1),
    ]

    found = await threads.reads.workflows_at(world.project_id, [*expected, *without], host)

    assert found == expected
    after = await threads.conversation.append_message(
        thread_id, text="Fictional words", mentions=(), client_key="after", actor=host
    )
    entries = world.connection.document_collection("threads_entries")
    assert await entries.delete_one({"_id": f"{thread_id}#{left.number}"})
    asked = [ThreadEntryRef(thread_id, n) for n in (switched.number, left.number, after.number)]
    assert await threads.reads.workflows_at(world.project_id, asked, host) == {asked[0]: reviewing}


async def test_a_turn_that_ran_no_step_of_the_workflow_names_none(
    processes_world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: processes.md, "made by": the Workflow's own step is its work, its request and its
    output. The same step version run on its own is not, without a key or under another, nor a
    reply under the step's key. Nobody is named where the Workflow no longer resolves."""
    world = processes_world
    threads, workflow_ = world.threads, str(world.workflow)

    async def requested(kind: TurnKind, key: str | None, step: str | None) -> int:
        entry = await threads.conversation.request_turn(
            thread_id,
            turn_kind=kind,
            step_key=key,
            step=None if step is None else VersionRef.parse(step),
            input_entries={},
            client_key=f"{kind.value}-{key}",
            actor=world.host,
        )
        return entry.number

    async def finished(count: int) -> list[ThreadEntry]:
        await socket.wait_for("turn.start", count=count)
        start = batch_support.started_turns(socket)[-1]
        await batch_support.annotate_and_finish(world, socket, start, place="Nirgendwo")
        await settle(world, socket)
        return list((await threads.runner.load(thread_id)).path)

    thread_id = (await _started(world, workflow_, world.bindings.content_version)).thread.thread_id
    async with connected(world) as socket:
        await threads.hosting.attach(thread_id, world.connector_id, world.host)
        path, asks = await finished(1), TurnRequestedPayload
        ((own, step),) = ((e.number, e.payload.step) for e in path if isinstance(e.payload, asks))
        others = [await requested(TurnKind.STEP, None, step)]
        await finished(2)
        others.append(await requested(TurnKind.STEP, "another", step))
        path = await finished(3)
        others.append(await requested(TurnKind.REPLY, "annotate", None))
    output, *more = (e.number for e in path if isinstance(e.payload, StepOutputPayload))
    assert len(more) == 2
    asked = [ThreadEntryRef(thread_id, n) for n in (own, output, *others, *more)]
    found = await threads.reads.workflows_at(world.project_id, asked, world.host)
    assert found == {asked[0]: workflow_, asked[1]: workflow_}

    async def unresolved(*_: object, **__: object) -> None:
        raise DmwError(ErrorCode.DEFINITION_INVALID, "The fictional Workflow does not resolve.")

    monkeypatch.setattr(OutlineReader, "planned", unresolved)
    assert await threads.reads.workflows_at(world.project_id, asked, world.host) == {}
