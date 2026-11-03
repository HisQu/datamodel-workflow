"""Spec: ADR-0043 acceptance, flattening (E1): one
skeleton, bound by the Workflows that nest it, flattens into ordinary flat steps; values and
wires reach the right uses; the plan is a pure function of the pinned versions; outcomes on a
nested export read the inner step; Draft the questions reads the intent and the annotations
as wired inputs. Pure; fictional items (D10)."""

from __future__ import annotations

import pytest

from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.declarations.fitting import DisabledCode, workflow_defaults_at
from dmw.content.process.declarations.input_sources import NOTHING_RAN, step_plans
from dmw.content.process.declarations.value_sources import ValueSource
from dmw.content.process.declarations.workflow_declarations import workflow_declarations
from dmw.content.process.declarations.workflow_readiness import readiness
from dmw.content.process.flattening import (
    AbstractOrigin,
    flatten_workflow,
)
from dmw.kernel.errors import DmwError
from tests.content.process.abstract_step_fixtures import (
    SKELETON_EXPORTS,
    SKELETON_STEPS,
    TOOL_STEP_CLASS,
    Fixture,
    abstract,
    content_of,
    declarations_of,
    flat_of,
    nest,
    problems_of,
    workflow,
)
from tests.content.process.item_checks import support


@pytest.fixture
def items() -> Fixture:
    return Fixture()


# 1 · One skeleton, two uses


def test_one_skeleton_flattens_into_both_of_its_uses(items: Fixture) -> None:
    annotation = flat_of(items, items.annotation_mode)
    questions = flat_of(items, items.draft_questions)

    assert [step.key for step in annotation.steps] == [
        "develop.examples.rank",
        "develop.produce",
        "develop.check",
        "develop.review",
        "save_annotations",
    ]
    assert annotation.step("develop.produce").step == items.annotate  # type: ignore[union-attr]
    assert annotation.step("develop.produce").abstract == AbstractOrigin(  # type: ignore[union-attr]
        workflow=items.skeleton, key="produce"
    )
    assert annotation.step("develop.produce").input_bindings == {  # type: ignore[union-attr]
        "examples": ("develop.examples.rank", "examples")
    }
    # The unbound optional `examples` is absent: no step, so no card and no skip entry.
    assert [step.key for step in questions.steps] == [
        "develop.produce",
        "develop.check",
        "develop.review",
    ]
    assert questions.step("develop.produce").input_bindings == {}  # type: ignore[union-attr]


def test_a_filled_abstract_step_is_placed_by_the_skeleton(items: Fixture) -> None:
    annotation = flat_of(items, items.annotation_mode)

    produce = annotation.step("develop.produce")
    assert produce is not None
    assert annotation.placement(produce) == (items.skeleton, "produce")


# 2 · The canonical pair


def test_modelling_mode_nests_annotation_mode_and_its_own_skeleton_use(items: Fixture) -> None:
    flat = flat_of(items, items.modelling_mode)

    keys = [step.key for step in flat.steps]
    assert "annotation.develop.produce" in keys
    assert "develop.produce" in keys
    assert flat.step("annotation.develop.produce").step == items.annotate  # type: ignore[union-attr]
    assert problems_of(items, content_of(items, items.modelling_mode)) == {}


# 4 · Different values per use


def test_each_use_keeps_its_own_count(items: Fixture) -> None:
    flat = flat_of(items, items.modelling_mode)
    read = items.repository.read

    assert workflow_defaults_at(flat, "annotation.develop.examples.rank", read) == {"count": 5}
    assert workflow_defaults_at(flat, "develop.examples.rank", read) == {"count": 3}


# 5 · Parent wiring, two levels deep


def test_a_parent_wires_a_childs_declared_input_two_levels_deep(items: Fixture) -> None:
    flat = flat_of(items, items.modelling_mode)

    produce = flat.step("questions.develop.produce")
    assert produce is not None
    assert produce.input_bindings["intent"] == ("intent", "comment")
    assert produce.binding_sites["intent"].within == ""
    assert produce.binding_sites["intent"].path == "steps.2.input_bindings.intent"


def test_a_run_asks_for_the_intent_once(items: Fixture) -> None:
    flat = flat_of(items, items.modelling_mode)
    content = content_of(items, items.modelling_mode)

    declarations = workflow_declarations(
        content.model_copy(update={"declared_inputs": None}),
        flat,
        declarations_of(items, flat),
        items.repository.read,
    )

    destinations = {item.destination for item in declarations.inputs}
    assert "questions.develop.produce.intent" not in destinations
    assert "questions.develop.produce.annotations" not in destinations


# 10 · Forbidden at run time


def test_a_start_value_named_after_an_abstract_step_is_unknown(items: Fixture) -> None:
    flat = flat_of(items, items.annotation_mode)
    declarations = workflow_declarations(
        content_of(items, items.annotation_mode),
        flat,
        declarations_of(items, flat),
        items.repository.read,
    )

    ready = readiness(
        declarations.inputs, (), {"produce": str(items.extract)}, {}, {}, types=core_types()
    )

    assert [(reason.code, reason.input) for reason in ready.reasons] == [
        (DisabledCode.UNKNOWN_INPUT, "produce")
    ]
    assert flat_of(items, items.annotation_mode).step("develop.produce").step == items.annotate  # type: ignore[union-attr]


def test_an_abstract_workflow_does_not_flatten_for_a_run(items: Fixture) -> None:
    with pytest.raises(DmwError) as refused:
        flat_of(items, items.skeleton)

    assert "not bound" in refused.value.message


def test_a_new_skeleton_version_leaves_the_pinned_one_unchanged(items: Fixture) -> None:
    before = flat_of(items, items.annotation_mode)
    rewired_check = abstract("check", [TOOL_STEP_CLASS], candidate=("produce", "answer"))
    items.add(
        170,
        workflow(
            "Develop a result",
            [*SKELETON_STEPS[:2], rewired_check, SKELETON_STEPS[3]],
            SKELETON_EXPORTS,
        ),
    )

    assert flat_of(items, items.annotation_mode) == before


# 14 · Nested outcomes


def test_an_outcome_on_a_nested_export_reads_the_inner_step(items: Fixture) -> None:
    flat = flat_of(items, items.modelling_mode)

    assert flat.resolved_outcomes is not None
    (outcome,) = flat.resolved_outcomes
    assert (outcome.step, outcome.part) == ("annotation.develop.check", "report")
    assert outcome.condition.step == "annotation"


def test_a_choice_of_a_sub_workflow_names_its_export(items: Fixture) -> None:
    with pytest.raises(ValueError, match="names the export"):
        workflow(
            "Choice",
            [nest("annotation", items.annotation_mode)],
            outcome_conditions=[{"kind": "choice_made", "step": "annotation", "choice": "keep"}],
        )


# 16 · Tonight's workaround is no longer needed


def test_draft_the_questions_reads_intent_and_annotations_as_wired_inputs(items: Fixture) -> None:
    flat = flat_of(items, items.modelling_mode)
    draft = flat.step("questions.develop.produce")
    plans = {
        plan.key: plan
        for plan in step_plans(
            flat, declarations_of(items, flat), {}, NOTHING_RAN, types=core_types()
        )
    }

    assert draft is not None
    assert draft.input_bindings["annotations"] == ("annotation.develop.review", "result")
    sources = {
        item.declaration.name: item.source for item in plans["questions.develop.produce"].inputs
    }
    assert sources["intent"] is ValueSource.WIRED_PENDING
    assert sources["annotations"] is ValueSource.WIRED_PENDING
    competency = flat_of(items, items.competency_questions).step("questions.develop.produce")
    assert competency is not None
    assert competency.input_bindings["intent"] == ("intent", "comment")
    assert problems_of(items, content_of(items, items.competency_questions)) == {}


def test_a_plain_nested_workflow_keeps_its_flat_plan(items: Fixture) -> None:
    """Compatibility: a Workflow that uses none of E1's fields flattens as before."""
    repository = support.Repository()
    _prepare, main = support.pipeline(repository)

    flat = flatten_workflow(main, repository.read, maximum_depth=3)

    assert [step.key for step in flat.steps] == ["prepare.expand", "again"]
    assert flat.steps[1].input_bindings == {"units": ("prepare.expand", "expanded")}
    assert all(step.abstract is None for step in flat.steps)
    assert items is not None
