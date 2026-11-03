"""Spec: Johannes, 3 Nov, 00:49 ("review steps share a common class right? A common step for
reviews that is built out for the sepcific review step that we put then in the actual
workflow. Like i jsut want to majke sure thigns are modular abuild and not throw away"),
binding as proposal 0.8, O1, "How E2 is built". Every review of a result (an input review, a
change set review, a result decision, a memory review) shares one common review part: the
input it reviews, whether each answer needs a comment, and the one Talk with the agent it may
offer. Each kind adds only its own decisions. A definition that offers no talk and names no
comment rule writes what it wrote before; an input review still names its comment rule, as
every stored one does. Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from dmw.content.process.step_responses import CommentRule, ReviewResponse
from dmw.content.public.process import StepContent
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

TALK: Final = str(VersionRef(ItemId.generate(), GitObjectId("d" * 40)))
REVIEWS: Final[tuple[tuple[str, str, list[str]], ...]] = (
    ("review_output", "annotations", ["annotations"]),
    ("review_change_set", "change_set", ["change_set"]),
    ("decide_results", "result", ["annotations", "instance_data", "result"]),
    ("review_memory", "memory", ["memory"]),
)


def _step(response: JsonValue, slot: str, accepts: list[str]) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Review the fictional result",
                "description": "",
                "instructions": "Review it.",
                "inputs": {slot: {"accepts": accepts, "required": True}},
                "response": response,
            },
        }
    )


@pytest.mark.parametrize(("kind", "slot", "accepts"), REVIEWS)
def test_every_review_kind_is_the_common_review_part_with_its_comment_rule_and_talk(
    kind: str, slot: str, accepts: list[str]
) -> None:
    written: JsonValue = {"kind": kind, "input": slot, "comment": "required", "talk": TALK}
    step = _step(written, slot, accepts)
    response = step.definition.response  # type: ignore[union-attr]
    assert isinstance(response, ReviewResponse)
    assert (response.input, response.comment_rule, response.talk) == (
        slot,
        CommentRule.REQUIRED,
        TALK,
    )
    assert step.model_dump(mode="json")["definition"]["response"] == written


@pytest.mark.parametrize(("kind", "slot", "accepts"), REVIEWS[1:])
def test_a_review_without_comment_rule_or_talk_writes_what_it_wrote_before(
    kind: str, slot: str, accepts: list[str]
) -> None:
    """A change set review, a result decision and a memory review stored before the common
    part keep their bytes: no comment rule and no talk are written for them."""
    step = _step({"kind": kind, "input": slot}, slot, accepts)
    response = step.definition.response  # type: ignore[union-attr]
    assert isinstance(response, ReviewResponse)
    assert response.comment_rule is CommentRule.OPTIONAL
    assert step.model_dump(mode="json")["definition"]["response"] == {"kind": kind, "input": slot}


def test_an_input_review_still_names_its_comment_rule() -> None:
    """Every stored input review names its comment rule (dmw-step/1 on): the common part
    does not make it optional for this kind."""
    with pytest.raises(ValidationError):
        _step({"kind": "review_output", "input": "annotations"}, "annotations", ["annotations"])
