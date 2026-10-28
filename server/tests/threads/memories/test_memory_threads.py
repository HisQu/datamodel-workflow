"""Each memory's own small Thread (ADR-0031 D5; built provisionally, awaiting acceptance):
a person keeps passages in a "Keep a memory" run, and the project's policy decides whether
its review step follows; an agent's proposal waits in a Thread of its own; a Thread lists
the memories kept from it; edits keep MEM-5's states. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import StepContent, WorkflowInputDeclaration, WorkflowPurpose
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.refs import VersionRef
from dmw.threads import (
    AgentMemoryPolicy,
    KeepMemoryAnswer,
    MemoryEvent,
    MemoryRights,
    MemoryScope,
    MemoryState,
    PassageAnswer,
    ThreadState,
    TurnKind,
)
from dmw.threads.domain.entries import (
    HumanInputPayload,
    HumanStepRequestedPayload,
    ProblemPayload,
)
from dmw.threads.memories.services.step_answers import MemoryStepAnswers
from tests.threads.memories.test_memories import QUOTE, _passage, _save, _thread
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.kernel.refs import ThreadEntryRef
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

_PASSAGES_INPUT: Final = WorkflowInputDeclaration.model_validate(
    {
        "name": "passages",
        "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
        "required": True,
        "label": "Passages",
        "description": "The passages to keep.",
        "destination": "keep.passages",
    }
)


def _human(name: str, inputs: dict[str, object], response: dict[str, object]) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": name,
                "description": name,
                "instructions": name,
                "inputs": inputs,
                "response": response,
            },
        }
    )


async def _keep_workflow(world: World) -> tuple[VersionRef, str]:
    """A fictional "Keep a memory": the keep step, then the review step on its result."""
    proposal = Proposal(world)
    keep = await proposal.add(
        _human(
            "Keep passages",
            {
                "passages": {"accepts": ["text"], "required": True},
                "origin": {"accepts": ["text"], "required": False},
            },
            {"kind": "keep_memory", "origin": "origin"},
        )
    )
    review = await proposal.add(
        _human(
            "Review the memory",
            {"memory": {"accepts": ["text"], "required": True}},
            {"kind": "review_memory", "input": "memory"},
        )
    )
    shipped = workflow(
        [
            use("keep", keep, start="on_request"),
            use("review", review, {"memory": {"from_step": "keep", "part": "result"}}),
        ]
    ).model_copy(
        update={"purpose": WorkflowPurpose.KEEP_MEMORY, "declared_inputs": (_PASSAGES_INPUT,)}
    )
    pipeline = await proposal.add(shipped)
    return VersionRef.parse(pipeline), str(await proposal.merge())


_MEMORY_INPUT: Final = WorkflowInputDeclaration.model_validate(
    {
        "name": "memory",
        "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
        "required": True,
        "label": "Memory",
        "description": "The proposed memory to review.",
        "destination": "review.memory",
    }
)


async def _review_workflow(world: World) -> None:
    """A fictional "Review memories": one review step, run with the memory as its value."""
    proposal = Proposal(world)
    review = await proposal.add(
        _human(
            "Review the memory",
            {"memory": {"accepts": ["text"], "required": True}},
            {"kind": "review_memory", "input": "memory"},
        )
    )
    shipped = workflow([use("review", review, start="on_request")]).model_copy(
        update={"purpose": WorkflowPurpose.REVIEW_MEMORIES, "declared_inputs": (_MEMORY_INPUT,)}
    )
    await proposal.add(shipped)
    await proposal.merge()


async def _keep_run(world: World, pipeline: VersionRef, version: str) -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Keep a fictional memory",
        workflow=pipeline,
        bindings=world.bindings.model_copy(update={"content_version": version}),
        settings=world.settings(),
        actor=world.host,
        client_key=f"keep-{version[-6:]}",
    )


def _answer(entry: ThreadEntryRef) -> KeepMemoryAnswer:
    return KeepMemoryAnswer(
        scope="project",
        title="Petitioner is a role",
        note=None,
        passages=(PassageAnswer(entry=entry, quote=QUOTE, occurrence=1),),
    )


async def _request(world: World, loaded: LoadedThread) -> int:
    return (
        await world.threads.conversation.request_turn(
            loaded.thread.thread_id,
            turn_kind=TurnKind.STEP,
            step_key="keep",
            step=None,
            input_entries={},
            input_values={"passages": QUOTE, "origin": str(loaded.thread.thread_id)},
            client_key="keep-run",
            actor=world.host,
        )
    ).number


async def test_a_keep_run_waits_for_its_passages_instead_of_logging_a_problem(
    world: World,
) -> None:
    """The keep step's passages are a person's input: the run does not ask the step by
    itself when it starts, so no `missing_input` problem comes before the web app asks it
    with them (F33)."""
    pipeline, version = await _keep_workflow(world)
    started = await _keep_run(world, pipeline, version)
    await world.threads.runner.advance(started.thread.thread_id)

    loaded = await world.threads.runner.load(started.thread.thread_id)
    assert not [entry for entry in loaded.path if isinstance(entry.payload, ProblemPayload)]
    assert loaded.view.open_human_step is None

    await _request(world, loaded)
    asked = await world.threads.runner.load(started.thread.thread_id)
    assert asked.view.open_human_step is not None
    assert asked.view.open_human_step.step_key == "keep"


async def test_the_project_policy_decides_whether_a_kept_memory_waits_for_review(
    world: World,
) -> None:
    memories = world.threads.memories.memories
    origin = await _thread(world)
    entry = await _passage(world, origin)
    pipeline, version = await _keep_workflow(world)

    # `confirm` (the default) and a keeper who may not approve: proposed, and the review
    # step waits for an approver.
    world.memory_permissions.rights_of[world.host] = MemoryRights(
        read=True, keep=True, edit=False, approve=False, administer=False
    )
    waiting = await _keep_run(world, pipeline, version)
    request = await _request(world, waiting)
    await world.threads.conversation.record_human_input(
        waiting.thread.thread_id,
        answers_entry=request,
        comment=None,
        choice=None,
        result=None,
        memory=_answer(entry),
        client_key="keep-answer",
        actor=world.host,
    )
    loaded = await world.threads.runner.load(waiting.thread.thread_id)
    (kept,) = await memories.catalogue(
        world.project_id, world.host, states=[MemoryState.PROPOSED], scope=None
    )
    assert kept.memory.kept_in == waiting.thread.thread_id
    assert kept.memory.attached_to is not None
    assert kept.memory.attached_to.thread_id == waiting.thread.thread_id
    assert loaded.view.open_human_step is not None
    assert loaded.view.open_human_step.step_key == "review"
    del world.memory_permissions.rights_of[world.host]
    with pytest.raises(DmwError) as wrong:
        await world.threads.conversation.record_human_input(
            waiting.thread.thread_id,
            answers_entry=loaded.view.open_human_step.request_entry,
            comment=None,
            choice="maybe",
            result=None,
            client_key="review-maybe",
            actor=world.host,
        )
    assert wrong.value.code is ErrorCode.OUTPUT_INVALID
    await world.threads.conversation.record_human_input(
        waiting.thread.thread_id,
        answers_entry=loaded.view.open_human_step.request_entry,
        comment=None,
        choice="confirm",
        result=None,
        client_key="review-confirm",
        actor=world.host,
    )
    confirmed = await memories.visible(kept.memory.memory_id, world.host)
    assert confirmed.state is MemoryState.ACTIVE
    assert (await world.threads.runner.load(waiting.thread.thread_id)).view.workflow_completed

    # `keep`: active at once, so no review follows and the Workflow completes.
    await memories.set_policy(world.project_id, AgentMemoryPolicy.KEEP, world.host)
    direct = await world.threads.starts.start(
        project_id=world.project_id,
        title="Keep another fictional memory",
        workflow=pipeline,
        bindings=world.bindings.model_copy(update={"content_version": version}),
        settings=world.settings(),
        actor=world.host,
        client_key="keep-direct",
    )
    request = await _request(world, direct)
    await world.threads.conversation.record_human_input(
        direct.thread.thread_id,
        answers_entry=request,
        comment=None,
        choice=None,
        result=None,
        memory=_answer(entry),
        client_key="keep-direct-answer",
        actor=world.host,
    )
    done = await world.threads.runner.load(direct.thread.thread_id)
    assert done.view.workflow_completed
    assert not any(
        isinstance(item.payload, HumanStepRequestedPayload) and item.payload.step_key == "review"
        for item in done.path
    )

    attached = await memories.catalogue(
        world.project_id,
        world.host,
        states=[MemoryState.ACTIVE],
        scope=None,
        attached_to=direct.thread.thread_id,
    )
    assert [reading.memory.kept_in for reading in attached] == [direct.thread.thread_id]
    (own,) = await memories.catalogue(
        world.project_id,
        world.host,
        states=list(MemoryState),
        scope=None,
        kept_in=direct.thread.thread_id,
    )
    assert own.memory.kept_in == direct.thread.thread_id


async def test_an_agents_proposal_waits_in_a_thread_of_its_own(world: World) -> None:
    """Saved in its turn's Thread, it waits in a "Review memories" run of its own."""
    memories = world.threads.memories.memories
    origin = await _thread(world)
    entry = await _passage(world, origin)
    await _review_workflow(world)

    proposal = await _save(world, entry, MemoryScope.PROJECT)
    assert proposal.state is MemoryState.PROPOSED
    kept = await world.threads.memory_threads.ensure_keep_thread(proposal)
    assert kept.kept_in is not None
    assert (await world.threads.memory_threads.ensure_keep_thread(kept)).kept_in == kept.kept_in
    loaded = await world.threads.runner.load(kept.kept_in)
    waiting = loaded.view.open_human_step
    assert waiting is not None
    assert waiting.step_key == "review"
    request = next(item for item in loaded.path if item.number == waiting.request_entry)
    assert isinstance(request.payload, HumanStepRequestedPayload)
    assert request.payload.inputs[0].text == str(proposal.memory_id)

    edited = await memories.edit(
        proposal.memory_id, title="Petitioner: a role", note="Reworded.", actor=world.host
    )
    assert (edited.title, edited.note, edited.state) == (
        "Petitioner: a role",
        "Reworded.",
        MemoryState.PROPOSED,
    )
    kept_at_once = await _save(world, entry, MemoryScope.PERSONAL)
    completed = await world.threads.memory_threads.ensure_keep_thread(kept_at_once)
    assert completed.kept_in is not None
    assert (await world.threads.runner.load(completed.kept_in)).view.workflow_completed

    # Another member answers the review in the saved Thread, if they may approve (ADR-0031
    # D5, as curators answer change set reviews, ADR-0026 D2); the host's writer rule
    # does not apply.
    colleague = UserId.generate()
    assert loaded.view.state is not ThreadState.LIVE
    world.memory_permissions.rights_of[colleague] = MemoryRights(
        read=True, keep=True, edit=False, approve=False, administer=False
    )
    with pytest.raises(DmwError) as not_approver:
        await world.threads.conversation.record_human_input(
            kept.kept_in,
            answers_entry=waiting.request_entry,
            comment=None,
            choice="confirm",
            result=None,
            client_key="review-not-approver",
            actor=colleague,
        )
    assert not_approver.value.code is ErrorCode.PERMISSION_DENIED
    world.memory_permissions.rights_of[colleague] = MemoryRights(
        read=True, keep=True, edit=False, approve=True, administer=False
    )
    await world.threads.conversation.record_human_input(
        kept.kept_in,
        answers_entry=waiting.request_entry,
        comment=None,
        choice="confirm",
        result=None,
        client_key="review-approver",
        actor=colleague,
    )
    confirmed = await memories.visible(proposal.memory_id, world.host)
    assert (confirmed.state, confirmed.confirmed_by) == (MemoryState.ACTIVE, colleague)
    assert (await world.threads.runner.load(kept.kept_in)).view.workflow_completed

    await memories.change(proposal.memory_id, MemoryEvent.RETIRE, world.host)
    with pytest.raises(DmwError) as retired:
        await memories.edit(proposal.memory_id, title="Too late", note=None, actor=world.host)
    assert retired.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_decisions_from_outside_settle_the_review_step_and_answers_stay_authorized(
    world: World,
) -> None:
    """A confirm or discard from the memory routes answers the review step waiting in the
    memory's Thread; an answer to an already decided memory still needs the right to
    decide it."""
    memories = world.threads.memories.memories
    entry = await _passage(world, await _thread(world))
    await _review_workflow(world)

    discarded = await world.threads.memory_threads.ensure_keep_thread(
        await _save(world, entry, MemoryScope.PROJECT)
    )
    assert discarded.kept_in is not None
    decided = await world.threads.memory_threads.decide(
        discarded.memory_id, MemoryEvent.DISCARD, world.host
    )
    assert decided.state is MemoryState.DISCARDED
    settled = await world.threads.runner.load(discarded.kept_in)
    assert settled.view.open_human_step is None
    assert settled.view.workflow_completed
    # A rerun review step is answered anew, not by the earlier decision's entry.
    rerun = await world.threads.conversation.request_turn(
        discarded.kept_in,
        turn_kind=TurnKind.STEP,
        step_key="review",
        step=None,
        input_entries={},
        input_values={"memory": str(discarded.memory_id)},
        client_key="review-rerun",
        actor=world.host,
    )
    await world.threads.memory_threads.decide(discarded.memory_id, MemoryEvent.DISCARD, world.host)
    after_rerun = await world.threads.runner.load(discarded.kept_in)
    assert after_rerun.view.open_human_step is None
    assert any(
        isinstance(item.payload, HumanInputPayload) and item.payload.answers_entry == rerun.number
        for item in after_rerun.path
    )

    confirmed = await world.threads.memory_threads.ensure_keep_thread(
        await _save(world, entry, MemoryScope.PROJECT)
    )
    assert confirmed.kept_in is not None
    waiting = (await world.threads.runner.load(confirmed.kept_in)).view.open_human_step
    assert waiting is not None
    # Decided directly, so the step still waits: a reader may not settle it by answering.
    await memories.change(confirmed.memory_id, MemoryEvent.CONFIRM, world.host)
    reader = UserId.generate()
    world.memory_permissions.rights_of[reader] = MemoryRights(
        read=True, keep=True, edit=False, approve=False, administer=False
    )
    with pytest.raises(DmwError) as refused:
        await world.threads.conversation.record_human_input(
            confirmed.kept_in,
            answers_entry=waiting.request_entry,
            comment=None,
            choice="confirm",
            result=None,
            client_key="reader-confirm",
            actor=reader,
        )
    assert refused.value.code is ErrorCode.PERMISSION_DENIED


async def test_a_retried_keep_answer_keeps_one_memory(world: World) -> None:
    origin = await _thread(world)
    entry = await _passage(world, origin)
    pipeline, version = await _keep_workflow(world)
    loaded = await _keep_run(world, pipeline, version)
    request_number = await _request(world, loaded)
    fresh = await world.threads.runner.load(loaded.thread.thread_id)
    request = next(item for item in fresh.path if item.number == request_number)
    assert isinstance(request.payload, HumanStepRequestedPayload)
    answers = MemoryStepAnswers(world.threads.memories.memories, world.threads.storage)

    first, racing = await asyncio.gather(
        answers.keep(fresh, request.payload, _answer(entry), world.host),
        answers.keep(fresh, request.payload, _answer(entry), world.host),
    )
    again = await answers.keep(fresh, request.payload, _answer(entry), world.host)

    assert first.result.value == racing.result.value == again.result.value
    kept = await world.threads.memories.memories.catalogue(
        world.project_id,
        world.host,
        states=list(MemoryState),
        scope=None,
        attached_to=loaded.thread.thread_id,
    )
    assert len(kept) == 1
