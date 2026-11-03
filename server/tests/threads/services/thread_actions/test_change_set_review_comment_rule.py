"""Spec: the common review part's comment rule (proposal 0.8, O1, "How E2 is built", Johannes
3 Nov) holds for a change set review too: a review that asks for a comment refuses a curator's
decision without one, before module B records anything, and takes it with one. Through the
real path over a disposable MongoDB with a fake connector; fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import StepContent
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads import ReviewAnswer
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.domain.turn_entries import ChangeSetResult
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.process_support import (
    TOOL_RUNS,
    Proposal,
    guideline_tool,
    tool_step,
    use,
    workflow,
)
from tests.threads.services.tool_turns.test_tool_turns import _finish, _value

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId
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


async def _review_asking_for_a_comment(world: World) -> tuple[ThreadId, int, ChangeSetResult]:
    """Render proposes a change set; its review, asking for a comment, waits."""
    proposal = Proposal(world)
    render = await proposal.add(
        tool_step(
            await proposal.add(guideline_tool()),
            propose={
                "output": "guideline",
                "as": {"kind": "artifact", "item": "new", "name": "Fictional guideline"},
                "title": "Render the fictional guideline",
            },
        )
    )
    review = await proposal.add(
        StepContent.model_validate(
            {
                "kind": "step",
                "definition": {
                    "kind": "human",
                    "name": "Review the change set",
                    "description": "",
                    "instructions": "Review the fictional change set; say why.",
                    "inputs": {"change_set": {"accepts": ["change_set"], "required": True}},
                    "response": {
                        "kind": "review_change_set",
                        "input": "change_set",
                        "comment": "required",
                    },
                },
            }
        )
    )
    pipeline = await proposal.add(
        workflow(
            [
                use("render", render),
                use("review", review, {"change_set": {"from_step": "render", "part": "result"}}),
            ]
        )
    )
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Render and review with a reason",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        await _finish(
            socket,
            at(socket.of_type("turn.start")[0], "payload"),
            {"guideline": _value("item", GUIDELINE)},
        )
        await asyncio.sleep(0.5)
    reloaded = await world.threads.runner.load(thread_id)
    waiting = reloaded.view.open_human_step
    assert waiting is not None
    (request,) = (
        entry.payload
        for entry in reloaded.path
        if entry.number == waiting.request_entry
        and isinstance(entry.payload, HumanStepRequestedPayload)
    )
    reviewed = request.reviewed_input()
    assert reviewed is not None
    assert isinstance(reviewed.value, ChangeSetResult)
    return thread_id, waiting.request_entry, reviewed.value


async def test_a_change_set_review_asking_for_a_comment_refuses_a_decision_without_one(
    processes_world: World,
) -> None:
    world = processes_world
    thread_id, request, change_set = await _review_asking_for_a_comment(world)
    curator = UserId.generate()
    world.curation.curators.add(curator)

    def answer(comment: str) -> ReviewAnswer:
        return ReviewAnswer(
            decision=ReviewDecisionKind.APPROVE,
            reviewed_head=GitObjectId.parse(change_set.head),
            comment=comment,
        )

    with pytest.raises(DmwError) as refused:
        await world.threads.conversation.record_human_input(
            thread_id,
            answers_entry=request,
            comment=None,
            choice=None,
            result=None,
            review=answer(""),
            client_key="bare-approval",
            actor=curator,
        )
    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    review = await world.content.reviews.review_view(
        ChangeSetId.parse(change_set.change_set_id), caller_covered=frozenset()
    )
    assert review.decisions == (), "nothing is recorded in module B for a refused answer"

    await world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=request,
        comment=None,
        choice=None,
        result=None,
        review=answer("The guideline reads well."),
        client_key="approval",
        actor=curator,
    )
    review = await world.content.reviews.review_view(
        ChangeSetId.parse(change_set.change_set_id), caller_covered=frozenset()
    )
    assert [decision.reviewer for decision in review.decisions] == [curator]
