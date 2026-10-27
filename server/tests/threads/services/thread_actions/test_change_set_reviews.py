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
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads import ReviewAnswer
from dmw.threads.domain.entries import HumanInputPayload, HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import ChangeSetResult
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.process_support import (
    TOOL_RUNS,
    Proposal,
    change_set_review_step,
    check_step,
    guideline_tool,
    tool_step,
    use,
    workflow,
)
from tests.threads.services.tool_turns.test_tool_turns import _finish, _value

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads import LoadedThread
    from tests.threads.support import World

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


async def _review_waiting(world: World) -> tuple[LoadedThread, int, ChangeSetResult]:
    """Render proposes a change set, the checks run, and the curators' review waits."""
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
    review = await proposal.add(change_set_review_step())
    from_render: JsonValue = {"change_set": {"from_step": "render", "part": "result"}}
    pipeline = await proposal.add(
        workflow(
            [
                use("render", render),
                use("check", check, from_render),
                use("review", review, from_render),
            ]
        )
    )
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
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        await _finish(
            socket,
            at(socket.of_type("turn.start")[0], "payload"),
            {"guideline": _value("item", GUIDELINE)},
        )
        await asyncio.sleep(0.5)
    reloaded = await world.threads.runner.load(loaded.thread.thread_id)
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


async def test_a_send_back_reaches_module_b_and_makes_the_proposing_step_due(
    world: World,
) -> None:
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
