"""Spec: threads.md, As built: content annotations after review (provisional, engine audit
E-01, E-04). With a `review_output` step that reviews the agent step's annotations, the
proposal is made from the answer, not at the turn's end; a skipped review proposes the
agent's set; without such a step nothing changes. Batches group through the same rule, a
delivered-again event returns the same proposal, and no review of content annotations
becomes knowledge data. Pure tests of the rule, then the real path over a disposable
MongoDB with a fake connector. Fictional entries only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import AnnotationDestination, OutputPartName
from dmw.kernel.ids import ItemId, ThreadId, TurnId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.batches import ChunkState, HumanStepHandling
from dmw.threads.domain.content_annotations import all_due, due_at
from dmw.threads.domain.entries import HumanInputPayload, HumanStepRequestedPayload
from dmw.threads.domain.path_types import WorkflowOutline
from dmw.threads.domain.turn_entries import Annotation, AnnotationSet, StepOutputPayload
from dmw.threads.events import ThreadEntryAppended
from dmw.threads.knowledge_recording.facts import HumanOutput, data_output_at
from dmw.threads.protocol.turns import TurnKind
from tests.threads.batch_support import (
    annotate_and_finish,
    chunked,
    content_annotation_workflow,
    planned_batch,
    settle,
    started_turns,
    with_entries,
)
from tests.threads.hub_support import connected
from tests.threads.log_builder import OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.content.public.versioning import ChangeSetRecord
    from dmw.threads.domain.entries import ThreadEntry
    from tests.threads.support import World

_BLOB = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad"
DOCUMENT = str(VersionRef(item_id=ItemId.generate(), version=GitObjectId(_BLOB)))
LABEL_LIST = str(VersionRef(item_id=ItemId.generate(), version=GitObjectId(_BLOB)))
REVIEWED = WorkflowOutline(
    workflow=OUTLINE.workflow,
    steps=tuple(
        replace(step, reviews=("annotate", OutputPartName.RESULT.value))
        if step.key == "review"
        else step
        for step in OUTLINE.steps
    ),
)


def _marks(quote: str, label: str) -> AnnotationSet:
    return AnnotationSet(
        output_kind="annotations",
        document=DOCUMENT,
        label_list=LABEL_LIST,
        annotations=(
            Annotation(
                segment=f"{DOCUMENT}#head",
                start=0,
                end=len(quote),
                quote=quote,
                label=label,
                note="",
            ),
        ),
    )


TWO_REVIEWS = WorkflowOutline(
    workflow=OUTLINE.workflow,
    steps=(*REVIEWED.steps, replace(REVIEWED.steps[1], key="second_review")),
)
"""Two `review_output` steps bound to the same result: the first one is the reviewer."""
CHAINED = WorkflowOutline(
    workflow=OUTLINE.workflow,
    steps=(
        *REVIEWED.steps,
        replace(REVIEWED.steps[1], key="second_review", reviews=("review", "result")),
    ),
)
"""A second review of the first review's result: the last one proposes (D22 (3))."""


AGENT = _marks("Sonstwo", "place")
EDITED = _marks("Ortwin", "person")


def _annotated(
    log: LogBuilder,
    destination: AnnotationDestination = AnnotationDestination.CONTENT_CHANGE_SET,
    supersedes: int | None = None,
) -> tuple[int, StepOutputPayload]:
    """An `annotate` turn whose annotations go to `destination`, which may withdraw a
    waiting review (`supersedes`); its output entry."""
    turn = TurnId.generate()
    request = log.requested(
        turn, step_key="annotate", required=True, destination=destination, supersedes=supersedes
    )
    output = log.step_output(turn, AGENT)
    log.finished(turn, request, output_entry=output)
    payload = next(entry.payload for entry in log.entries if entry.number == output)
    assert isinstance(payload, StepOutputPayload)
    return output, payload


def _path(log: LogBuilder) -> tuple[ThreadEntry, ...]:
    return tuple(log.entries)


def test_without_a_review_step_the_agents_set_is_due_when_its_turn_completes() -> None:
    log = LogBuilder().started(workflow=True)
    output, _ = _annotated(log)
    due = due_at(_path(log), OUTLINE, output + 1)
    assert due is not None
    assert (due.annotations, due.origin_entry, due.output_entry) == (AGENT, output, output)


def test_with_a_review_step_the_answer_is_due_and_the_turn_end_is_not() -> None:
    log = LogBuilder().started(workflow=True)
    output, reviewed = _annotated(log)
    assert due_at(_path(log), REVIEWED, output + 1) is None
    request = log.human_step("review", reviews=reviewed)
    for answered in (AGENT, EDITED):
        answer = log.answered(request, answered)
        due = due_at(_path(log), REVIEWED, answer)
        assert due is not None
        assert (due.annotations, due.origin_entry, due.output_entry) == (answered, answer, output)
        assert due.request.step_key == "annotate", "the versions are the agent turn's"


def test_an_answer_is_not_due_when_the_workflow_has_no_such_review_step() -> None:
    """The turn's end already proposed the set; an answer must not propose it again."""
    log = LogBuilder().started(workflow=True)
    _, reviewed = _annotated(log)
    answer = log.answered(log.human_step("review", reviews=reviewed), EDITED)
    assert due_at(_path(log), OUTLINE, answer) is None


def test_a_skipped_review_makes_the_agents_set_due_once() -> None:
    log = LogBuilder().started(workflow=True)
    output, _ = _annotated(log)
    skip = log.skipped("review")
    due = due_at(_path(log), REVIEWED, skip)
    assert due is not None
    assert (due.annotations, due.origin_entry) == (AGENT, output)
    again = log.skipped("review")
    assert due_at(_path(log), REVIEWED, again) is None, "a second skip"
    assert due_at(_path(log), OUTLINE, skip) is None, "no review step was skipped"


def test_a_skip_after_the_answer_proposes_nothing_more() -> None:
    log = LogBuilder().started(workflow=True)
    _, reviewed = _annotated(log)
    answer = log.answered(log.human_step("review", reviews=reviewed), EDITED)
    skip = log.skipped("review")
    assert due_at(_path(log), REVIEWED, skip) is None
    assert [due.origin_entry for due in all_due(_path(log), REVIEWED)] == [answer]


def test_a_rerun_after_the_review_waits_for_the_review_to_run_again() -> None:
    log = LogBuilder().started(workflow=True)
    output, reviewed = _annotated(log)
    first = log.answered(log.human_step("review", reviews=reviewed), EDITED)
    rerun, again = _annotated(log)
    assert due_at(_path(log), REVIEWED, rerun + 1) is None
    second = log.answered(log.human_step("review", reviews=again), AGENT)
    assert [(due.origin_entry, due.output_entry) for due in all_due(_path(log), REVIEWED)] == [
        (first, output),
        (second, rerun),
    ]


def test_a_skip_settles_what_the_withdrawn_request_showed() -> None:
    """The agent step ran again while its review waited: the skip settles the output the
    review showed, and the newer output waits for a review of its own."""
    log = LogBuilder().started(workflow=True)
    output, reviewed = _annotated(log)
    log.human_step("review", reviews=reviewed)
    _annotated(log)
    skip = log.skipped("review")
    due = due_at(_path(log), REVIEWED, skip)
    assert due is not None
    assert due.output_entry == output


def test_only_the_first_review_step_settles_the_set() -> None:
    log = LogBuilder().started(workflow=True)
    _, reviewed = _annotated(log)
    answer = log.answered(log.human_step("review", reviews=reviewed), EDITED)
    log.skipped("second_review")
    assert [due.origin_entry for due in all_due(_path(log), TWO_REVIEWS)] == [answer]


def _first_review_answered(log: LogBuilder) -> tuple[int, int, HumanInputPayload]:
    """The agent's output entry, the first review's answer entry and that answer."""
    output, reviewed = _annotated(log)
    first = log.answered(log.human_step("review", reviews=reviewed), EDITED)
    shown = next(entry.payload for entry in log.entries if entry.number == first)
    assert isinstance(shown, HumanInputPayload)
    return output, first, shown


def test_in_a_chain_of_reviews_the_last_one_proposes() -> None:
    log = LogBuilder().started(workflow=True)
    output, first, shown = _first_review_answered(log)
    assert due_at(_path(log), CHAINED, first) is None, "the first review's answer goes on"
    second = log.answered(log.human_step("second_review", reviews=shown), AGENT)

    due = due_at(_path(log), CHAINED, second)

    assert due is not None
    assert (due.annotations, due.origin_entry, due.output_entry) == (AGENT, second, output)
    assert due.request.step_key == "annotate", "the versions are the agent turn's"
    assert [found.origin_entry for found in all_due(_path(log), CHAINED)] == [second]


@pytest.mark.parametrize("asked", [False, True], ids=["never asked", "request withdrawn"])
def test_skipping_the_last_review_proposes_the_earlier_reviews_answer(*, asked: bool) -> None:
    log = LogBuilder().started(workflow=True)
    output, first, shown = _first_review_answered(log)
    if asked:
        log.human_step("second_review", reviews=shown)
    skip = log.skipped("second_review")

    due = due_at(_path(log), CHAINED, skip)

    assert due is not None
    assert (due.annotations, due.origin_entry, due.output_entry) == (EDITED, first, output)


def test_an_answer_to_a_superseded_review_proposes_nothing() -> None:
    """RF-03: the rerun's own review proposes, with the rerun's output; an answer to the
    request it superseded is history only. Skipping the new review proposes the rerun's
    set, not the older one."""
    log = LogBuilder().started(workflow=True)
    _, reviewed = _annotated(log)
    waiting = log.human_step("review", reviews=reviewed)
    rerun, again = _annotated(log, supersedes=waiting)
    late = log.answered(waiting, EDITED)
    assert due_at(_path(log), REVIEWED, late) is None
    answer = log.answered(log.human_step("review", reviews=again), AGENT)
    assert [(due.origin_entry, due.output_entry) for due in all_due(_path(log), REVIEWED)] == [
        (answer, rerun)
    ]

    skipping = LogBuilder().started(workflow=True)
    _, reviewed = _annotated(skipping)
    waiting = skipping.human_step("review", reviews=reviewed)
    rerun, _ = _annotated(skipping, supersedes=waiting)
    skip = skipping.skipped("review")
    due = due_at(_path(skipping), REVIEWED, skip)
    assert due is not None
    assert due.output_entry == rerun


def test_a_rerun_while_the_review_waits_is_not_grouped_with_the_reviewed_set() -> None:
    """E-01: a batch groups through `all_due`, so a completed rerun of the agent step
    joins no chunk until a review settles it."""
    log = LogBuilder().started(workflow=True)
    output, reviewed = _annotated(log)
    request = log.human_step("review", reviews=reviewed)
    _annotated(log)
    answer = log.answered(request, EDITED)
    found = [
        (due.origin_entry, due.output_entry, due.annotations)
        for due in all_due(_path(log), REVIEWED)
    ]
    assert found == [(answer, output, EDITED)]


@pytest.mark.parametrize(
    ("destination", "is_data"),
    [
        (AnnotationDestination.CONTENT_CHANGE_SET, False),
        (AnnotationDestination.KNOWLEDGE_DATA, True),
    ],
)
def test_a_second_review_follows_the_chain_to_the_destination(
    destination: AnnotationDestination, *, is_data: bool
) -> None:
    """E-01: a review of a reviewed result is knowledge data only if the agent output at
    the start of the chain is."""
    log = LogBuilder().started(workflow=True)
    _, reviewed = _annotated(log, destination)
    first = log.answered(log.human_step("review", reviews=reviewed), EDITED)
    shown = next(entry.payload for entry in log.entries if entry.number == first)
    assert isinstance(shown, HumanInputPayload)
    second = log.answered(log.human_step("second_review", reviews=shown), AGENT)
    for answer in (first, second):
        assert isinstance(data_output_at(_path(log), answer), HumanOutput) is is_data, answer


# ---------------------------------------------------------------- the real path


async def _proposals(world: World) -> list[ChangeSetRecord]:
    listed = await world.content.project_change_sets.list_change_sets(
        world.project_id, state=None, limit=50
    )
    return [record for record in listed if record.title.endswith("from step annotate")]


async def _artifact(world: World, record: ChangeSetRecord) -> object:
    view = await world.content.project_change_sets.change_set_view(record.change_set_id)
    (artifact,) = (item for item in view.diff.items if item.kind.value == "artifact")
    assert artifact.new is not None
    return (await world.content.process_items.open_artifact(artifact.new)).content


async def _annotated_thread(world: World, workflow: tuple[VersionRef, object]) -> ThreadId:
    """A Thread on the Workflow whose `annotate` turn submitted one mark and finished."""
    pipeline, version = workflow
    async with connected(world) as socket:
        loaded = await world.threads.starts.start(
            project_id=world.project_id,
            title="Annotate a fictional entry",
            workflow=pipeline,
            bindings=world.bindings.model_copy(update={"content_version": str(version)}),
            settings=world.settings(),
            actor=world.host,
            client_key="start",
        )
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        (start,) = started_turns(socket)
        await annotate_and_finish(world, socket, start, place="Nirgendwo")
        await settle(world, socket)
    return loaded.thread.thread_id


async def _delivered_again(world: World, thread_id: ThreadId, number: int) -> None:
    """E-04: the log publishes an entry's event again after an interrupted append."""
    await world.events.publish(
        ThreadEntryAppended(thread_id=thread_id, project_id=world.project_id, number=number)
    )
    await settle(world)


async def _review(world: World, thread_id: ThreadId, *, edit: str | None) -> ThreadEntry:
    """Answer the open review: confirm the agent's set, or replace its mark by one that
    marks the quote `edit` at the start of the entry as a person."""
    loaded = await world.threads.runner.load(thread_id)
    assert loaded.view.open_human_step is not None
    number = loaded.view.open_human_step.request_entry
    request = next(entry.payload for entry in loaded.path if entry.number == number)
    assert isinstance(request, HumanStepRequestedPayload)
    reviewed = request.reviewed_input()
    assert reviewed is not None
    assert isinstance(reviewed.value, AnnotationSet)
    result = reviewed.value
    if edit is not None:
        segment = result.annotations[0].segment
        mark = Annotation(
            segment=segment, start=0, end=len(edit), quote=edit, label="person", note=""
        )
        result = result.model_copy(update={"annotations": (mark,)})
    return await world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=number,
        comment=None,
        choice=None,
        result=result,
        client_key="review",
        actor=world.host,
    )


@pytest.mark.mongo_integration
@pytest.mark.asyncio
@pytest.mark.parametrize("edit", [False, True], ids=["confirmed", "edited"])
async def test_the_review_answer_is_proposed_with_the_answer_as_origin(
    world: World, *, edit: bool
) -> None:
    thread_id = await _annotated_thread(
        world, await content_annotation_workflow(world, review_output=True)
    )
    assert await _proposals(world) == [], "nothing is proposed before the review"
    path = (await world.threads.runner.load(thread_id)).path
    agent = next(
        entry.payload.output for entry in path if isinstance(entry.payload, StepOutputPayload)
    )
    assert isinstance(agent, AnnotationSet)

    answer = await _review(world, thread_id, edit="Ortwin" if edit else None)
    assert isinstance(answer.payload, HumanInputPayload)
    retried = await world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=answer.payload.answers_entry,
        comment=None,
        choice=None,
        result=answer.payload.result,
        client_key="review",
        actor=world.host,
    )
    assert retried.number == answer.number, "a retry returns the answer written first"
    await settle(world)
    await _delivered_again(world, thread_id, answer.number)

    (proposal,) = await _proposals(world)
    assert proposal.origin is not None
    assert [(ref.thread_id, ref.entry_number) for ref in proposal.origin.thread_entries] == [
        (thread_id, answer.number)
    ]
    content = await _artifact(world, proposal)
    assert isinstance(content, dict)
    marks = [(mark["quote"], mark["label"]) for mark in content["annotations"]]
    assert marks == ([("Ortwin", "person")] if edit else [("Nirgendwo", "place")])
    assert content["label_list"] == agent.label_list, "the reviewed result keeps its versions"


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_without_a_review_step_the_turns_end_proposes_as_before(world: World) -> None:
    thread_id = await _annotated_thread(world, await content_annotation_workflow(world))
    path = (await world.threads.runner.load(thread_id)).path
    output = next(entry.number for entry in path if isinstance(entry.payload, StepOutputPayload))
    await _delivered_again(world, thread_id, output + 1)  # its turn_finished
    (proposal,) = await _proposals(world)
    assert proposal.origin is not None
    assert [ref.entry_number for ref in proposal.origin.thread_entries] == [output]


@pytest.mark.mongo_integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("human_steps", "rerun"),
    [
        (HumanStepHandling.SKIP, False),
        (HumanStepHandling.QUEUE, False),
        (HumanStepHandling.QUEUE, True),
    ],
    ids=["skip", "queue", "queue-with-rerun"],
)
async def test_a_chunk_groups_reviewed_sets_and_skipped_reviews_alike(
    world: World, human_steps: HumanStepHandling, *, rerun: bool
) -> None:
    """A batch that skips the review groups the agent's set, origin its output; one that
    queues it groups the edited set, origin the answer, and leaves out a rerun made while
    the review waited. No child proposes its own."""
    corpus = await with_entries(world, 1)
    reviewed = await content_annotation_workflow(world, review_output=True)
    async with connected(world) as socket:
        batch = await planned_batch(
            world,
            corpus,
            scope={"documents": ["2/1"]},
            workflow_version=reviewed,
            human_steps=human_steps,
            change_sets=chunked(1),
        )
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start")
        for start in started_turns(socket):
            await annotate_and_finish(world, socket, start)
        await settle(world, socket)
        (item,) = await world.threads.batches.storage.items.all_of(batch.batch_id)
        assert item.thread_id is not None
        if rerun:
            await world.threads.conversation.request_turn(
                item.thread_id,
                turn_kind=TurnKind.STEP,
                step_key="annotate",
                step=None,
                input_entries={},
                client_key="rerun",
                actor=world.host,
            )
            await socket.wait_for("turn.start", count=2)
            await annotate_and_finish(world, socket, started_turns(socket)[-1])
            await settle(world, socket)
        if human_steps is HumanStepHandling.QUEUE:
            expected = (await _review(world, item.thread_id, edit="Wendel")).number
        else:
            path = (await world.threads.runner.load(item.thread_id)).path
            expected = next(
                entry.number for entry in path if isinstance(entry.payload, StepOutputPayload)
            )
        await settle(world, socket)

    (chunk,) = await world.threads.batches.storage.chunks.of_batch(batch.batch_id)
    assert chunk.state is ChunkState.PROPOSED
    assert await _proposals(world) == [], "the child Thread proposed nothing of its own"
    listed = await world.content.project_change_sets.list_change_sets(
        world.project_id, state=None, limit=50
    )
    (grouped,) = [record for record in listed if record.title.startswith("Fictional batch:")]
    assert grouped.origin is not None
    assert [ref.entry_number for ref in grouped.origin.thread_entries] == [expected]
    content = await _artifact(world, grouped)
    assert isinstance(content, dict)
    quotes = [mark["quote"] for mark in content["annotations"]]
    assert quotes == (["Wendel"] if human_steps is HumanStepHandling.QUEUE else ["Sonstwo"])
