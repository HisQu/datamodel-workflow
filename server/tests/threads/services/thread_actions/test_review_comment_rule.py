"""Spec: the common review part's comment rule (proposal 0.8, O1, "How E2 is built", Johannes
3 Nov) holds for every review kind, not only for an input review: a review that asks for a
comment refuses an answer without one, whatever its kind's own decisions; one that names no
rule leaves the comment to them. Pure: the answer's check against the frozen request."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.services.thread_actions.human_responses import check_response
from tests.threads.services.turns.test_fork_point_binding import STEP

if TYPE_CHECKING:
    from pydantic import JsonValue


def _request(response: dict[str, JsonValue]) -> HumanStepRequestedPayload:
    return HumanStepRequestedPayload(
        kind="human_step_requested",
        step_key="review",
        step=STEP,
        instructions="Decide the fictional result.",
        inputs=(),
        response=response,
    )


@pytest.mark.parametrize(
    ("kind", "choice"), [("decide_results", "accept"), ("review_memory", "confirm")]
)
def test_a_review_asking_for_a_comment_refuses_an_answer_without_one(
    kind: str, choice: str
) -> None:
    request = _request({"kind": kind, "input": "result", "comment": "required"})
    with pytest.raises(DmwError) as refused:
        check_response(request, comment="  ", choice=choice, result=None)
    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    check_response(request, comment="Checked against the entry.", choice=choice, result=None)


@pytest.mark.parametrize(
    ("kind", "choice"), [("decide_results", "accept"), ("review_memory", "confirm")]
)
def test_a_review_naming_no_comment_rule_takes_an_answer_without_one(
    kind: str, choice: str
) -> None:
    check_response(
        _request({"kind": kind, "input": "result"}), comment=None, choice=choice, result=None
    )
