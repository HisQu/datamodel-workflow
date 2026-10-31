"""The two step axes in the process graph (WD-1+3): each placement says whether it needs a
person, each step version whether an LLM carries out part of it, as module B's step plans
and declarations decide; true and false are both written. Fictional content only."""

from __future__ import annotations

from typing import Final

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.step_axis_triples import step_axis_statements
from dmw.content.process.graph.vocabulary import DMWP
from dmw.kernel.ids import ItemId
from dmw.kernel.instance_iris import InstanceIris, workflow_step_of
from dmw.kernel.rdf import Literal
from dmw.kernel.rdf_vocabularies import XSD_BOOLEAN
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import (
    REVIEW_STEP,
    annotation_step,
    proposal_step,
    workflow,
)

IRIS: Final = InstanceIris("http://dmw.test/id")
PROMPT: Final = f"{ItemId.generate()}@{'b' * 40}"
YES: Final = Literal("true", XSD_BOOLEAN)
NO: Final = Literal("false", XSD_BOOLEAN)


def _reference() -> VersionRef:
    return VersionRef.parse(f"{ItemId.generate()}@{'a' * 40}")


ANNOTATE: Final = _reference()
REVIEW: Final = _reference()
PROPOSE: Final = _reference()
WORKFLOW: Final = _reference()
VERSIONS: Final = (
    # Reads only the Thread's subject and a pinned label list: its inputs are covered.
    ProcessItemVersion(ANNOTATE, annotation_step(PROMPT, str(ItemId.generate()))),
    ProcessItemVersion(REVIEW, REVIEW_STEP),
    # Both inputs are wired to the review.
    ProcessItemVersion(PROPOSE, proposal_step(PROMPT)),
    ProcessItemVersion(WORKFLOW, workflow(str(ANNOTATE), str(REVIEW), str(PROPOSE))),
)


def test_each_placement_says_whether_it_needs_a_person() -> None:
    statements = step_axis_statements(VERSIONS, IRIS, {}, {}, core_types())
    placed = IRIS.item_version(WORKFLOW)

    assert {
        (subject, value)
        for subject, predicate, value in statements
        if predicate == DMWP.term("needsPersonInput")
    } == {
        (workflow_step_of(placed, "annotate"), NO),
        (workflow_step_of(placed, "review"), YES),
        (workflow_step_of(placed, "propose"), NO),
    }


def test_each_step_version_says_whether_an_llm_carries_out_part_of_it() -> None:
    statements = step_axis_statements(VERSIONS, IRIS, {}, {}, core_types())

    assert {
        (subject, value)
        for subject, predicate, value in statements
        if predicate == DMWP.term("involvesLlm")
    } == {
        (IRIS.item_version(ANNOTATE), YES),
        (IRIS.item_version(REVIEW), NO),
        (IRIS.item_version(PROPOSE), YES),
    }


def test_a_workflow_whose_pins_do_not_resolve_states_no_placement() -> None:
    """Unknown is not false: without its steps the Workflow's placements say nothing."""
    statements = step_axis_statements(VERSIONS[3:], IRIS, {}, {}, core_types())

    assert [
        statement for statement in statements if statement[1] == DMWP.term("needsPersonInput")
    ] == []
