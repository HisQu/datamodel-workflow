"""Spec: the common review part's comment rule (proposal 0.8, O1, "How E2 is built", Johannes
3 Nov) holds for a change set review too: a review that asks for a comment refuses a curator's
decision without one, before module B records anything, and takes it with one. Through the
real path over a disposable MongoDB with a fake connector; fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import StepContent
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.threads import ReviewAnswer
from tests.support import in_a_team_by_default
from tests.threads.services.thread_actions.test_change_set_reviews import _review_waiting

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def _review_asking_for_a_comment() -> StepContent:
    return StepContent.model_validate(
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


async def test_a_change_set_review_asking_for_a_comment_refuses_a_decision_without_one(
    processes_world: World,
) -> None:
    world = processes_world
    loaded, request, change_set = await _review_waiting(
        world, review_step=_review_asking_for_a_comment()
    )
    thread_id = loaded.thread.thread_id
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
        ChangeSetId.parse(change_set.change_set_id),
        caller_covered=frozenset(),
        second_reviewer_required=in_a_team_by_default,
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
        ChangeSetId.parse(change_set.change_set_id),
        caller_covered=frozenset(),
        second_reviewer_required=in_a_team_by_default,
    )
    assert [decision.reviewer for decision in review.decisions] == [curator]
