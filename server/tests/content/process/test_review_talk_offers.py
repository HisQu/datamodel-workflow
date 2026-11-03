"""Spec: E2 of the workflow design proposal (2 Nov, section 10.2, 10.4 item 3; WI-10.4 "that
shoudl be somethign that can be done on any review step"; 0.8, O1, "How E2 is built"). A
change-set review, a result decision and a memory review offer Talk with the agent as an
input review does: the step definition takes the same pinned `talk`, keeps it when written
out, and the process graph states it with `dmwp:offersTalk`. Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.graph.item_triples import item_version_quads
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.steps import StepContent
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from tests.content.process.graph.process_graph_inputs import IRIS

if TYPE_CHECKING:
    from pydantic import JsonValue

TALK: Final = VersionRef(ItemId.generate(), GitObjectId("d" * 40))
REVIEWS: Final[tuple[tuple[str, str, list[str]], ...]] = (
    ("review_change_set", "change_set", ["change_set"]),
    ("decide_results", "result", ["annotations", "instance_data", "result"]),
    ("review_memory", "memory", ["memory"]),
)


def _review(kind: str, slot: str, accepts: list[str]) -> StepContent:
    response: JsonValue = {"kind": kind, "input": slot, "talk": str(TALK)}
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Review the fictional result",
                "description": "",
                "instructions": "Review it, or talk with the agent that made it.",
                "inputs": {slot: {"accepts": accepts, "required": True}},
                "response": response,
            },
        }
    )


@pytest.mark.parametrize(("kind", "slot", "accepts"), REVIEWS)
def test_a_change_set_review_and_a_result_decision_offer_a_talk_step(
    kind: str, slot: str, accepts: list[str]
) -> None:
    step = _review(kind, slot, accepts)
    assert step.model_dump(mode="json")["definition"]["response"]["talk"] == str(TALK)

    version = ProcessItemVersion(
        reference=VersionRef(ItemId.generate(), GitObjectId("e" * 40)), content=step
    )
    offered = [
        quad
        for quad in item_version_quads(version, IRIS)
        if quad.predicate == DMWP.term("offersTalk")
    ]
    assert [quad.object for quad in offered] == [IRIS.item_version(TALK)]


@pytest.mark.parametrize(("kind", "slot", "accepts"), REVIEWS)
def test_without_talk_the_review_writes_out_as_before(
    kind: str, slot: str, accepts: list[str]
) -> None:
    """A review that offers no talk keeps the bytes it had, so stored items keep their digest."""
    step = StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Review the fictional result",
                "description": "",
                "instructions": "Review it.",
                "inputs": {slot: {"accepts": accepts, "required": True}},
                "response": {"kind": kind, "input": slot},
            },
        }
    )
    assert step.model_dump(mode="json")["definition"]["response"] == {"kind": kind, "input": slot}
