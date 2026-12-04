"""Spec (workflow-design-proposal.md §0.4 Extraction, §6, §10.2 E4; WI-9.1 to 9.3, WI-12.7 to
12.9): batch operations are ordinary Workflow tool steps. A Run plans, a person confirms the
plan, `run_units` runs each unit as a sub-Run and waits for them, `assemble` assembles the
vita, and one person decision accepts it. A resume repeats no completed paid call; a
partial or stale assembly is never accepted as complete; a change to a reviewed part
invalidates what was made from it; a vita in one unit takes one decision, not two. A large
batch needs a released model and a pilot first (R10).
MongoDB, a fake connector, fictional entries and people only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.public.process import (
    AboxBatchContent,
    ArtifactContent,
    StepContent,
    ValueKind,
)
from dmw.data import CurationDecisionKind, ResultKey
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ThreadId, UserId
from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef, VersionRef
from dmw.threads.batches.services.step_runs import LARGE_BATCH_VITAE
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload, ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import ToolValueOutput, TurnRequestedPayload
from dmw.threads.preparation.step_catalogue.batch_catalogue import (
    ASSEMBLE_VITA,
    PLAN_BATCHES,
    RUN_PLAN_UNITS,
)
from dmw.threads.protocol.turns import TurnKind
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.threads.batch_support import settle, started_turns
from tests.threads.batches.test_plan_executor import submit, unit_pipeline
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, use, workflow
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from pydantic import JsonValue

    from dmw.threads.domain.entries import ThreadEntry
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

CURATOR: Final = UserId.generate()
LONG: Final = ("long", "Invented head.\n" + "\n".join(f"{n}. " + "x" * 1600 for n in range(1, 4)))
"""One vita the plan splits in two parts: u2 is made from u1. Each regest is about 401 tokens
(characters / 4): the whole vita (about 1207) is more than one call's 1100, the first two
regests fit the first part, the third fits the second beside its 400 tokens of earlier part."""
SHORT: Final = ("short-a", "Invented A.\n1. A short petition.")
_ITEM_SLOT: Final[JsonValue] = {"accepts": ["item"], "required": True}


async def _corpus(world: World, *records: tuple[str, str]) -> None:
    old = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    imported = await world.content.corpora.import_documents(
        corpus_id=old.collection_id,
        request=CorpusImportRequest(
            records=tuple(CorpusImportRecord(key=key, text=text) for key, text in records),
            mode=ImportMode.REPLACE_ALL,
            segmentation=REGISTER_SEGMENTATION,
        ),
        expected_version=old.commit,
        actor=world.host,
    )
    world.bindings = world.bindings.model_copy(
        update={"corpus_version": str(imported.version), "subject": None}
    )


def _person(name: str, slot: str, response: JsonValue) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": name,
                "description": "A fictional person step.",
                "instructions": "Decide.",
                "inputs": {slot: _ITEM_SLOT},
                "response": response,
            },
        }
    )


async def _extraction(world: World) -> tuple[str, CollectionVersionRef]:
    """The Extraction root of §0.4: plan, review_plan, run_units on request, assemble and
    review_vita, with a unit Workflow that extracts and reviews each unit."""
    proposal = Proposal(world)
    planner = await proposal.add(
        tool_step(
            str(PLAN_BATCHES),
            inputs={
                "units": {
                    "source": "selector",
                    "selector": {
                        "kind": "source_scope",
                        "version": 1,
                        "scope": {"corpus": "bound"},
                    },
                }
            },
            parameters={
                "context_tokens": 1120,
                "output_tokens": 20,
                "earlier_context_tokens": 400,
                "batch_size": 2,
            },
        )
    )
    review_plan = await proposal.add(
        _person(
            "Confirm the plan",
            "plan",
            {"kind": "review_output", "input": "plan", "comment": "optional"},
        )
    )
    units = await unit_pipeline(proposal, review=True)
    run_units = await proposal.add(
        tool_step(
            str(RUN_PLAN_UNITS),
            inputs={
                "plan": {"source": "input", "input": "plan"},
                "workflow": {
                    "source": "selector",
                    "selector": {"kind": "item", "version": 1, "item": {"version": units}},
                },
            },
            input_slots={"plan": _ITEM_SLOT},
        )
    )
    assemble = await proposal.add(
        tool_step(
            str(ASSEMBLE_VITA),
            inputs={
                "plan": {"source": "input", "input": "plan"},
                "outputs": {"source": "input", "input": "outputs"},
            },
            input_slots={
                "plan": _ITEM_SLOT,
                "outputs": {"accepts": ["item_refs"], "required": True},
            },
        )
    )
    review_vita = await proposal.add(
        _person("Accept the vita", "vita", {"kind": "decide_results", "input": "vita"})
    )
    reviewed: JsonValue = {"from_step": "review_plan", "part": "result"}
    pipeline = await proposal.add(
        workflow(
            [
                use("plan", planner),
                use("review_plan", review_plan, {"plan": {"from_step": "plan", "part": "plan"}}),
                use("run_units", run_units, {"plan": reviewed}, start="on_request"),
                use(
                    "assemble",
                    assemble,
                    {"plan": reviewed, "outputs": {"from_step": "run_units", "part": "units"}},
                ),
                use(
                    "review_vita",
                    review_vita,
                    {"vita": {"from_step": "assemble", "part": "assembly"}},
                ),
            ]
        )
    )
    return pipeline, await proposal.merge()


async def _start(world: World, pipeline: str, version: CollectionVersionRef) -> ThreadId:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Extract fictional vitae",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="extraction",
    )
    thread = loaded.thread.thread_id
    await world.threads.hosting.attach(thread, world.connector_id, world.host)
    return thread


async def _waiting(world: World, thread: ThreadId, step_key: str) -> int:
    async def read() -> int | None:
        waiting = (await world.threads.runner.load(thread)).view.open_human_step
        return (
            waiting.request_entry if waiting is not None and waiting.step_key == step_key else None
        )

    return await wait_until(read, f"{step_key} to wait for a person")


async def _confirm(world: World, thread: ThreadId, step_key: str, part: tuple[str, str]) -> int:
    request = await _waiting(world, thread, step_key)
    result = (await world.threads.runner.load(thread)).view.outputs[part].structured
    answered = await world.threads.conversation.record_human_input(
        thread,
        answers_entry=request,
        comment=None,
        choice=None,
        result=result,
        client_key=f"confirm-{step_key}-{request}",
        actor=world.host,
    )
    return answered.number


async def _request(world: World, thread: ThreadId, step_key: str) -> None:
    await world.threads.conversation.request_turn(
        thread,
        turn_kind=TurnKind.STEP,
        step_key=step_key,
        step=None,
        input_entries={},
        client_key=f"request-{step_key}-{ThreadId.generate()}",
        actor=world.host,
    )


async def _decide(world: World, thread: ThreadId, request: int, choice: str) -> None:
    await world.threads.conversation.record_human_input(
        thread,
        answers_entry=request,
        comment=None if choice == "accept" else "Fictional reason.",
        choice=choice,
        result=None,
        client_key=f"{choice}-{request}",
        actor=CURATOR,
    )


async def _path(world: World, thread: ThreadId) -> tuple[ThreadEntry, ...]:
    return (await world.threads.runner.load(thread)).path


def _finished(path: tuple[ThreadEntry, ...], step_key: str) -> ToolTurnFinishedPayload:
    requested = {
        entry.payload.turn_id
        for entry in path
        if isinstance(entry.payload, ToolTurnRequestedPayload)
        and entry.payload.step_key == step_key
    }
    finished = [
        entry.payload
        for entry in path
        if isinstance(entry.payload, ToolTurnFinishedPayload) and entry.payload.turn_id in requested
    ]
    assert finished, f"{step_key} finished"
    return finished[-1]


def _number(path: tuple[ThreadEntry, ...], step_key: str, kind: type[object]) -> int:
    for entry in path:
        payload = entry.payload
        if isinstance(payload, ToolTurnFinishedPayload) and kind is ToolTurnFinishedPayload:
            if payload is _finished(path, step_key):
                return entry.number
        elif isinstance(payload, kind) and getattr(payload, "step_key", None) == step_key:
            return entry.number
    msg = f"no {kind.__name__} for {step_key}"
    raise AssertionError(msg)


def _assembly(world_path: tuple[ThreadEntry, ...]) -> AboxBatchContent:
    finished = _finished(world_path, "assemble")
    outputs = {
        entry.number: entry.payload
        for entry in world_path
        if entry.number in finished.output_entries
    }
    for payload in outputs.values():
        output = getattr(payload, "output", None)
        # The assembly is the item output; `abox` beside it is the assembled instance data.
        if (
            isinstance(output, ToolValueOutput)
            and output.value_kind is ValueKind.ITEM
            and isinstance(output.value, dict)
        ):
            artifact = ArtifactContent.model_validate(output.value.get("content"))
            if artifact.schema_name == "dmw-abox-batch/1":
                return AboxBatchContent.model_validate(artifact.content)
    msg = "the assembly output"
    raise AssertionError(msg)


def _key(reference: str) -> ResultKey:
    ref = ThreadEntryRef.parse(reference)
    return ResultKey(ref.thread_id, ref.entry_number, 0)


async def test_one_entry_runs_its_unit_as_a_sub_run_then_assembles_and_decides_once(
    processes_world: World,
) -> None:
    """One entry: plan → its one unit as a sub-Run → assembly → review, in that order on the
    Run. The unit holds the whole vita, so its own review is left to the vita review: one
    accept decides the result."""
    world = processes_world
    world.curation.curators.add(CURATOR)
    await _corpus(world, SHORT)
    pipeline, version = await _extraction(world)
    async with connected(world, features=[TOOL_RUNS]) as socket:
        thread = await _start(world, pipeline, version)
        await _confirm(world, thread, "review_plan", ("plan", "plan"))
        await _request(world, thread, "run_units")
        await socket.wait_for("turn.start")
        start = started_turns(socket)[0]
        unit = ThreadId.parse(str(start["thread_id"]))
        assert unit != thread, "the unit runs as its own sub-Run"
        waiting = await world.threads.runner.load(thread)
        assert waiting.view.open_turn is not None, "run_units waits while its unit runs"
        await submit(world, socket, start)
        request = await _waiting(world, thread, "review_vita")
        await settle(world, socket)

    sub_run = await world.threads.runner.load(unit)
    assert sub_run.view.step_progress["review"].state is StepProgressState.SKIPPED, (
        "a vita in one unit is not reviewed twice"
    )
    path = await _path(world, thread)
    order = [
        _number(path, "plan", ToolTurnFinishedPayload),
        _number(path, "review_plan", HumanStepRequestedPayload),
        _number(path, "run_units", ToolTurnFinishedPayload),
        _number(path, "assemble", ToolTurnFinishedPayload),
        _number(path, "review_vita", HumanStepRequestedPayload),
    ]
    assert order == sorted(order), "plan, then the units, then the assembly, then review"
    assert _finished(path, "run_units").problem is None
    assembly = _assembly(path)
    assert assembly.complete
    assert assembly.part_outputs[0].startswith(str(unit))

    await _decide(world, thread, request, "accept")
    assert len(world.knowledge.decided) == 1, "one decision for the one result"
    (key, decision) = next(iter(world.knowledge.decided.items()))
    assert key == str(_key(assembly.part_outputs[0]))
    assert (decision.kind, decision.curator) == (CurationDecisionKind.ACCEPT, str(CURATOR))
    assert world.knowledge.checked == [(key,)], "checked once before it was accepted"


async def _split_vita_with_a_stop(world: World) -> tuple[ThreadId, ThreadId, ThreadId, int]:
    """Runs a split vita to its review, with a stop after the first part's call: the Run,
    both parts' sub-Runs and the waiting vita review."""
    await _corpus(world, LONG)
    pipeline, version = await _extraction(world)
    async with connected(world, features=[TOOL_RUNS]) as socket:
        thread = await _start(world, pipeline, version)
        await _confirm(world, thread, "review_plan", ("plan", "plan"))
        await _request(world, thread, "run_units")
        await socket.wait_for("turn.start")
        first = started_turns(socket)[0]
        await submit(world, socket, first)
        u1 = ThreadId.parse(str(first["thread_id"]))
        await _waiting(world, u1, "review")
        completed = str(first["turn_id"])

    # A stop: a new module and a new connector session, with the first part's call done.
    restarted = world.restarted()
    await restarted.recover()
    world.threads = restarted
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await restarted.batches.scheduler.sweep()
        await _confirm(world, u1, "review", ("extract", "result"))
        await socket.wait_for("turn.start")
        second = started_turns(socket)[0]
        assert str(second["turn_id"]) != completed, "the first part's call is not made again"
        await submit(world, socket, second)
        u2 = ThreadId.parse(str(second["thread_id"]))
        await _confirm(world, u2, "review", ("extract", "result"))
        request = await _waiting(world, thread, "review_vita")
        await settle(world, socket)
    return thread, u1, u2, request


async def test_a_split_vita_resumes_without_repeating_calls_and_refuses_a_stale_part(
    processes_world: World,
) -> None:
    """A vita split in two: each part is reviewed in its sub-Run, the second made from the
    first. A stop between them repeats no completed call. Once the first part's review
    changes after the assembly, neither it nor the part made from it is current: accepting
    is refused, and a new assembly is not complete."""
    world = processes_world
    world.curation.curators.add(CURATOR)
    thread, u1, u2, request = await _split_vita_with_a_stop(world)

    for unit in (u1, u2):
        requests = [
            e for e in await _path(world, unit) if isinstance(e.payload, TurnRequestedPayload)
        ]
        assert len(requests) == 1, "each part's extraction was asked for once"
    run_requests = [
        e
        for e in await _path(world, thread)
        if isinstance(e.payload, ToolTurnRequestedPayload) and e.payload.step_key == "run_units"
    ]
    assert len(run_requests) == 1, "the step's batch was found again, not started again"
    assembled = _assembly(await _path(world, thread))
    assert assembled.complete
    parts = tuple(str(_key(reference)) for reference in assembled.part_outputs)
    assert len(parts) == 2

    # Accepting checks both parts together, once, and a blocked check decides nothing.
    world.knowledge.failing_checks.add(parts[1])
    with pytest.raises(DmwError) as blocked:
        await _decide(world, thread, request, "accept")
    assert blocked.value.code is ErrorCode.ACCEPTANCE_BLOCKED_BY_CHECKS
    assert world.knowledge.checked == [parts], "one check of the parts' union"
    assert not world.knowledge.decided

    # The first part's review is given again after the assembly: a new final output.
    await _request(world, u1, "review")
    await _confirm(world, u1, "review", ("extract", "result"))
    with pytest.raises(DmwError) as refused:
        await _decide(world, thread, request, "accept")
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert not world.knowledge.decided, "nothing is accepted from a stale assembly"
    assert world.knowledge.checked == [parts], "a stale assembly is refused before checks"

    await _request(world, thread, "assemble")
    await wait_until(
        _assembled_again(world, thread, after=request), "the vita to be assembled again"
    )
    again = _assembly(await _path(world, thread))
    assert not again.complete
    assert again.stale_units == ("u1", "u2"), "the changed part, and the part made from it"
    with pytest.raises(DmwError) as partial:
        await _decide(world, thread, await _waiting(world, thread, "review_vita"), "accept")
    assert partial.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert not world.knowledge.decided


def _assembled_again(
    world: World, thread: ThreadId, *, after: int
) -> Callable[[], Awaitable[bool | None]]:
    async def read() -> bool | None:
        path = await _path(world, thread)
        return True if _number(path, "assemble", ToolTurnFinishedPayload) > after else None

    return read


async def test_a_large_batch_needs_a_released_model_and_a_pilot(processes_world: World) -> None:
    """R10: more than LARGE_BATCH_VITAE vitae and no pilot of this unit Workflow at this
    model version: the step fails before any unit runs."""
    world = processes_world
    vitae = [(f"short-{n}", f"Invented {n}.\n1. A petition.") for n in range(LARGE_BATCH_VITAE + 1)]
    await _corpus(world, *vitae)
    pipeline, version = await _extraction(world)
    async with connected(world, features=[TOOL_RUNS]) as socket:
        thread = await _start(world, pipeline, version)
        await _confirm(world, thread, "review_plan", ("plan", "plan"))
        await _request(world, thread, "run_units")

        async def failed() -> bool | None:
            loaded = await world.threads.runner.load(thread)
            state = loaded.view.step_progress["run_units"].state
            return True if state is StepProgressState.FAILED else None

        await wait_until(failed, "run_units to fail")
        assert not socket.of_type("turn.start"), "no unit ran"
    problem = _finished(await _path(world, thread), "run_units").problem
    assert problem is not None
    assert problem.code == ErrorCode.ILLEGAL_STATE_TRANSITION.identifier
    assert not await world.threads.batches.storage.batches.list_of_project(
        world.project_id, limit=10
    ), "no batch exists"
