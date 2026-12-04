"""Spec: ADR-0026-D2 and D7, curators answer a Thread's `review_change_set` step. Module B
records each decision first, with module A's coverage; a non-curator is refused and nothing
is written; an approval leaves the step waiting; asking to merge is admitted by B's merge
rules and settles the step; a send-back makes the proposing step due on request. Fictional
data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.reviews import ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetEvent, ChangeSetState
from dmw.content.services.reviews.reviews import ReviewService
from dmw.kernel.action_decisions import StepRefusal
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads import ReviewAnswer
from dmw.threads.domain.entries import (
    HumanInputPayload,
    HumanStepRequestedPayload,
    OutcomeNoticePayload,
)
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind
from dmw.threads.persistence.threads import THREADS_COLLECTION_NAME
from dmw.threads.services.thread_actions.review_outcomes import ReviewOutcomes
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.process_support import (
    TOOL_RUNS,
    Proposal,
    change_set_review_step,
    check_step,
    guideline_tool,
    merge_after_review,
    tool_step,
    use,
    workflow,
)
from tests.threads.tool_run_support import finish_run
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from pydantic import JsonValue

    from dmw.content.public.process import StepContent
    from dmw.threads import LoadedThread
    from tests.threads.support import World

    type MoreSteps = Callable[[Proposal], Awaitable[list[JsonValue]]]

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

GUIDELINE: Final[JsonValue] = {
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


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _review_waiting(
    world: World, *, review_step: StepContent | None = None, then: MoreSteps | None = None
) -> tuple[LoadedThread, int, ChangeSetResult]:
    """Render proposes a change set, the checks run, and the curators' review waits; `then`
    adds the steps that follow the review. `review_step` is the review's own step, if not the
    plain one."""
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
    review = await proposal.add(review_step or change_set_review_step())
    from_render: JsonValue = {"change_set": {"from_step": "render", "part": "result"}}
    steps = [
        use("render", render),
        use("check", check, from_render),
        use("review", review, from_render),
    ]
    steps += [] if then is None else await then(proposal)
    pipeline = await proposal.add(workflow(steps))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Render and review",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id

    async def review_requested() -> LoadedThread | None:
        current = await world.threads.runner.load(thread_id)
        waiting = current.view.open_human_step
        return current if waiting is not None and waiting.step_key == "review" else None

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        await finish_run(
            socket, at(socket.of_type("turn.start")[0], "payload"), {"guideline": GUIDELINE}
        )
        reloaded = await wait_until(review_requested, "the review's request")
    request = reloaded.view.open_human_step
    assert request is not None
    (payload,) = (
        entry.payload
        for entry in reloaded.path
        if entry.number == request.request_entry
        and isinstance(entry.payload, HumanStepRequestedPayload)
    )
    reviewed = payload.reviewed_input()
    assert reviewed is not None
    assert isinstance(reviewed.value, ChangeSetResult)
    return reloaded, request.request_entry, reviewed.value


async def _answer(
    world: World,
    loaded: LoadedThread,
    request: int,
    decision: ReviewDecisionKind,
    head: str,
    *,
    by: UserId,
    comment: str = "",
) -> HumanInputPayload:
    entry = await world.threads.conversation.record_human_input(
        loaded.thread.thread_id,
        answers_entry=request,
        comment=None,
        choice=None,
        result=None,
        review=ReviewAnswer(
            decision=decision, reviewed_head=GitObjectId.parse(head), comment=comment
        ),
        client_key=f"{decision.value}-{by}",
        actor=by,
    )
    assert isinstance(entry.payload, HumanInputPayload)
    return entry.payload


async def test_curators_decide_through_module_b_and_a_merge_request_settles_the_review(
    world: World,
) -> None:
    loaded, request, change_set = await _review_waiting(world)
    first, second, stranger = UserId.generate(), UserId.generate(), UserId.generate()
    world.curation.curators.update({first, second})
    change_set_id = ChangeSetId.parse(change_set.change_set_id)

    with pytest.raises(DmwError) as refused:
        await _answer(
            world, loaded, request, ReviewDecisionKind.APPROVE, change_set.head, by=stranger
        )
    assert refused.value.code is ErrorCode.PERMISSION_DENIED

    await _answer(world, loaded, request, ReviewDecisionKind.APPROVE, change_set.head, by=first)
    review = await world.content.reviews.review_view(change_set_id, caller_covered=frozenset())
    assert [d.reviewer for d in review.decisions] == [first]
    waiting = await world.threads.runner.load(loaded.thread.thread_id)
    assert waiting.view.open_human_step is not None, "an approval leaves the step waiting"

    answer = await _answer(
        world,
        loaded,
        request,
        ReviewDecisionKind.MERGE,
        change_set.head,
        by=second,
        comment="Both of us looked.",
    )
    assert answer.review is not None
    assert answer.result == change_set
    settled = await world.threads.runner.load(loaded.thread.thread_id)
    assert settled.view.open_human_step is None
    assert settled.view.step_progress["review"].state is StepProgressState.DONE
    record = await world.content.change_sets.change_set(change_set_id)
    assert record.state is ChangeSetState.OPEN, "the merge step merges, not the answer"


async def test_a_send_back_reaches_module_b_and_makes_the_proposing_step_due(world: World) -> None:
    loaded, request, change_set = await _review_waiting(world)
    curator = UserId.generate()
    world.curation.curators.add(curator)

    answer = await _answer(
        world,
        loaded,
        request,
        ReviewDecisionKind.REQUEST_CHANGES,
        change_set.head,
        by=curator,
        comment="Name the fictional people's roles too.",
    )
    assert answer.review is not None
    assert answer.review.send_back_to == "render"
    record = await world.content.change_sets.change_set(ChangeSetId.parse(change_set.change_set_id))
    assert record.state is ChangeSetState.SENT_BACK
    after = await world.threads.runner.load(loaded.thread.thread_id)
    render = after.view.step_progress["render"]
    assert render.state is StepProgressState.DUE
    assert not render.automatic_eligible, "a send-back starts on request (ADR-0026 Q6)"
    assert after.view.step_progress["review"].state is StepProgressState.NOT_DUE


async def _approve_and_ask_to_merge(
    world: World, loaded: LoadedThread, request: int, change_set: ChangeSetResult
) -> tuple[UserId, UserId]:
    first, second = UserId.generate(), UserId.generate()
    world.curation.curators.update({first, second})
    await _answer(world, loaded, request, ReviewDecisionKind.APPROVE, change_set.head, by=first)
    await _answer(
        world,
        loaded,
        request,
        ReviewDecisionKind.MERGE,
        change_set.head,
        by=second,
        comment="Both of us looked.",
    )
    return first, second


async def test_the_merge_step_merges_as_the_curator_who_asked(world: World) -> None:
    """ADR-0026-D2 and D7: the built-in step merges after the answer, as its curator."""
    loaded, request, change_set = await _review_waiting(world, then=merge_after_review)
    _, second = await _approve_and_ask_to_merge(world, loaded, request, change_set)

    change_set_id = ChangeSetId.parse(change_set.change_set_id)
    record = await world.content.change_sets.change_set(change_set_id)
    assert record.state is ChangeSetState.MERGED
    review = await world.content.reviews.review_view(change_set_id, caller_covered=frozenset())
    merge = review.decisions[0]
    assert merge.kind is ReviewDecisionKind.MERGE
    assert merge.reviewer == second, "the curator who asked, not the host"
    assert merge.comment == "Both of us looked."
    after = await world.threads.runner.load(loaded.thread.thread_id)
    assert after.view.step_progress["merge"].state is StepProgressState.DONE
    assert after.view.workflow_completed


async def _notices(world: World, loaded: LoadedThread) -> list[OutcomeNoticePayload]:
    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    return [e.payload for e in entries if isinstance(e.payload, OutcomeNoticePayload)]


async def test_the_thread_learns_the_merge_once_and_a_fork_cannot_answer(world: World) -> None:
    """ADR-0026-D3 and D4: the Thread that proposed and reviews the change set gets one
    notice of the merge; a fork of it shows the review read-only."""
    loaded, request, change_set = await _review_waiting(world, then=merge_after_review)
    curator = UserId.generate()
    world.curation.curators.add(curator)
    fork = await world.threads.starts.fork(
        loaded.thread.thread_id,
        at_entry=request,
        title="A fictional fork",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="fork",
    )
    forked = await world.threads.runner.load(fork.thread.thread_id)
    waiting = forked.view.open_human_step
    assert waiting is not None, "the fork shows the review too"
    with pytest.raises(DmwError) as refused:
        await _answer(
            world,
            forked,
            waiting.request_entry,
            ReviewDecisionKind.APPROVE,
            change_set.head,
            by=curator,
        )
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert refused.value.details["review_thread_id"] == str(loaded.thread.thread_id)

    await _approve_and_ask_to_merge(world, loaded, request, change_set)

    (notice,) = await _notices(world, loaded)
    assert notice.outcome is ChangeSetEvent.MERGE
    assert notice.merged_head == change_set.head
    after = await world.threads.runner.load(loaded.thread.thread_id)
    assert after.view.latest_outcome == notice
    assert await _notices(world, fork) == [], "a fork is no origin and no review Thread"


async def test_a_notice_lost_at_a_stop_is_written_at_startup(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0026-D4: events are the fast path; B stays the truth, and startup reconciles."""

    async def lost(outcomes: ReviewOutcomes, change_set_id: object) -> None:
        del outcomes, change_set_id  # the server stops before the notice is written

    loaded, request, change_set = await _review_waiting(world)
    curator = UserId.generate()
    world.curation.curators.add(curator)
    with monkeypatch.context() as patch:
        patch.setattr(ReviewOutcomes, "note", lost)
        await _answer(
            world,
            loaded,
            request,
            ReviewDecisionKind.SCRAP,
            change_set.head,
            by=curator,
            comment="Superseded by a fictional rewrite.",
        )
    assert await _notices(world, loaded) == []

    await world.restarted().recover()
    await world.restarted().recover()

    (notice,) = await _notices(world, loaded)
    assert notice.outcome is ChangeSetEvent.SCRAP
    assert notice.reason == "Superseded by a fictional rewrite."


async def test_a_skip_while_the_decision_is_recorded_refuses_the_answer_and_keeps_the_log(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The answer is appended only where its request still waits: a skip that landed
    meanwhile, without the runner's lock, never leaves an answer to no open step."""
    loaded, request, change_set = await _review_waiting(world)
    curator = UserId.generate()
    world.curation.curators.add(curator)
    decide = ReviewService.decide
    thread_id = loaded.thread.thread_id
    skips: list[asyncio.Task[object]] = []

    async def skipped() -> bool | None:
        current = await world.threads.runner.load(thread_id)
        return True if current.view.open_human_step is None else None

    async def decide_while_skipped(self: ReviewService, *args: object, **kwargs: object) -> object:
        recorded = await decide(self, *args, **kwargs)  # type: ignore[arg-type]
        current = await world.threads.runner.load(thread_id)
        # Another request skips the step meanwhile; it appends without the runner's lock.
        skips.append(
            asyncio.create_task(
                world.threads.hosting.workflow_action(
                    thread_id,
                    event=WorkflowEventKind.SKIPPED,
                    step_key="review",
                    expected_last_entry=current.view.last_number,
                    actor=world.host,
                )
            )
        )
        await wait_until(skipped, f"review step in Thread {thread_id} to be skipped", within=10)
        return recorded

    monkeypatch.setattr(ReviewService, "decide", decide_while_skipped)
    with pytest.raises(DmwError) as refused:
        await _answer(
            world, loaded, request, ReviewDecisionKind.APPROVE, change_set.head, by=curator
        )
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    await asyncio.wait_for(skips[0], timeout=10)
    after = await world.threads.runner.load(thread_id)
    assert after.view.step_progress["review"].state is StepProgressState.SKIPPED


async def test_the_review_routes_answer_in_the_step_that_decides_the_change_set(
    world: World,
) -> None:
    """ADR-0026-D6: a route's decision is the review step's answer; once the step no longer
    waits, the route is refused with the review Thread named, and writes nothing beside it."""
    loaded, _, change_set = await _review_waiting(world)
    curator = UserId.generate()
    world.curation.curators.add(curator)
    reviews = world.threads.change_set_reviews
    change_set_id = ChangeSetId.parse(change_set.change_set_id)
    waiting = (await world.threads.runner.load(loaded.thread.thread_id)).view.open_human_step
    assert waiting is not None
    # As a rerun leaves it: an earlier change set's subject still names the step, which now
    # waits on another change set.
    earlier = ChangeSetId.generate()
    subjects = world.content.review_subjects
    await subjects.claim(earlier, thread_id=loaded.thread.thread_id, step_key=waiting.step_key)
    with pytest.raises(DmwError) as elsewhere:
        await reviews.answer(
            loaded.thread.thread_id,
            answers_entry=waiting.request_entry,
            answer=ReviewAnswer(
                decision=ReviewDecisionKind.SCRAP,
                reviewed_head=GitObjectId.parse(change_set.head),
                comment="Addressed to another change set.",
            ),
            idempotency_key="human-input:route-other",
            actor=curator,
            change_set_id=earlier,
        )
    assert elsewhere.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION, (
        "a route decides only the change set it names"
    )
    assert await reviews.subject_refusal(earlier) is StepRefusal.STEP_NOT_ANSWERABLE
    assert await reviews.subject_refusal(change_set_id) is None, "the step waits"

    entry = await reviews.answer_subject(
        change_set_id,
        answer=ReviewAnswer(
            decision=ReviewDecisionKind.SCRAP,
            reviewed_head=GitObjectId.parse(change_set.head),
            comment="Fictional duplicate.",
        ),
        client_key="route-scrap",
        actor=curator,
    )
    assert entry is not None
    assert entry.thread_id == str(loaded.thread.thread_id)
    with pytest.raises(DmwError) as refused:
        await reviews.answer_subject(
            change_set_id,
            answer=ReviewAnswer(
                decision=ReviewDecisionKind.APPROVE,
                reviewed_head=GitObjectId.parse(change_set.head),
                comment="",
            ),
            client_key="route-late",
            actor=curator,
        )
    assert refused.value.details["review_thread_id"] == str(loaded.thread.thread_id)
    served = await reviews.subject_refusal(change_set_id)
    assert served is StepRefusal.STEP_NOT_ANSWERABLE, "served as the route refuses it"
    assert (
        await reviews.answer_subject(
            ChangeSetId.generate(),
            answer=ReviewAnswer(
                decision=ReviewDecisionKind.APPROVE,
                reviewed_head=GitObjectId.parse(change_set.head),
                comment="",
            ),
            client_key="route-none",
            actor=curator,
        )
        is None
    ), "no Thread step decides it"


async def test_a_runs_list_line_names_the_change_set_its_waiting_review_decides(
    world: World,
) -> None:
    """Sol r2 R1 on P3 (batch 73): the list line's waiting person step names the change set it
    decides, so the sidebar matches the inbox's review by that change set. A record of the
    shape before it reads none, and is written with it at startup."""
    loaded, _request, change_set = await _review_waiting(world)
    thread_id = loaded.thread.thread_id
    listed = await world.threads.reads.listing(thread_id)
    assert listed is not None
    assert listed.projection.open_human_step is not None
    assert listed.projection.open_human_step.change_set_id == change_set.change_set_id

    collection = world.connection.document_collection(THREADS_COLLECTION_NAME)
    await collection.update_many(
        {"_id": thread_id.value},
        {"$unset": {"open_human_step_change_set": ""}, "$set": {"projection_version": 4}},
    )
    older = await world.threads.reads.listing(thread_id)
    assert older is not None
    assert older.projection.open_human_step is not None
    assert older.projection.open_human_step.change_set_id is None

    restarted = world.restarted()
    await restarted.recover()
    recovered = await restarted.reads.listing(thread_id)
    assert recovered is not None
    assert recovered.projection.open_human_step == listed.projection.open_human_step
