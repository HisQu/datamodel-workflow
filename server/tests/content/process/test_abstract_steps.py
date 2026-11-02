"""Spec: ADR-0043's acceptance case (E1 abstract steps bound by the nesting Workflow, E6 one
typed fit rule; built provisionally, awaiting acceptance). A skeleton Workflow leaves steps
abstract; a Workflow that nests it binds each to an exact step or Workflow version and wires
the child's open inputs from its own earlier steps; flattening resolves it all into ordinary
flat steps, and every wire is checked by ADR-0032 D7. Pure; fictional items (D10)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.declarations.fitting import (
    DisabledCode,
    ValueSource,
    readiness,
    workflow_defaults_at,
)
from dmw.content.process.declarations.input_sources import NOTHING_RAN, step_plans
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.declarations.workflow_declarations import workflow_declarations
from dmw.content.process.definition_rules import definition_problems
from dmw.content.process.flattening import (
    AbstractOrigin,
    flatten_draft,
    flatten_workflow,
    tool_interface,
)
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.vocabulary_types import STEP_CLASS
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.errors import DmwError, ErrorCode
from tests.content.process.abstract_step_fixtures import (
    HUMAN_STEP_CLASS,
    SKELETON_EXPORTS,
    SKELETON_STEPS,
    TOOL_STEP_CLASS,
    Fixture,
    abstract,
    declared,
    nest,
    use,
    workflow,
)
from tests.content.process.item_checks import support

if TYPE_CHECKING:
    from dmw.content.process.declarations.step_declarations import StepDeclarations
    from dmw.content.process.flattening import FlatWorkflow
    from dmw.kernel.refs import VersionRef


@pytest.fixture
def items() -> Fixture:
    return Fixture()


def _flat(items: Fixture, reference: VersionRef) -> FlatWorkflow:
    return flatten_workflow(reference, items.repository.read, maximum_depth=3)


def _problems(items: Fixture, content: WorkflowContent) -> dict[str, str]:
    """Each path with its problems' messages, joined."""
    found: dict[str, str] = {}
    for problem in definition_problems(content, "content", items.repository.context()):
        found[problem.path] = " | ".join(filter(None, (found.get(problem.path), problem.message)))
    return found


def _content(items: Fixture, reference: VersionRef) -> WorkflowContent:
    content = items.repository.read(reference)
    assert isinstance(content, WorkflowContent)
    return content


def _refusal(items: Fixture, content: WorkflowContent) -> str:
    with pytest.raises(DmwError) as refused:
        flatten_draft(content, items.repository.read, maximum_depth=3)
    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    return refused.value.message


def _declarations(items: Fixture, flat: FlatWorkflow) -> dict[str, StepDeclarations]:
    found: dict[str, StepDeclarations] = {}
    for step in flat.steps:
        tool = (
            tool_interface(
                step.definition, items.repository.read, items.repository.context().catalogue
            )
            if isinstance(step.definition, ToolStepDefinition)
            else None
        )
        found[step.key] = step_declarations(step.definition, tool)
    return found


# 1 · One skeleton, two uses


def test_one_skeleton_flattens_into_both_of_its_uses(items: Fixture) -> None:
    annotation = _flat(items, items.annotation_mode)
    questions = _flat(items, items.draft_questions)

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
    annotation = _flat(items, items.annotation_mode)

    produce = annotation.step("develop.produce")
    assert produce is not None
    assert annotation.placement(produce) == (items.skeleton, "produce")


# 2 · The canonical pair


def test_modelling_mode_nests_annotation_mode_and_its_own_skeleton_use(items: Fixture) -> None:
    flat = _flat(items, items.modelling_mode)

    keys = [step.key for step in flat.steps]
    assert "annotation.develop.produce" in keys
    assert "develop.produce" in keys
    assert flat.step("annotation.develop.produce").step == items.annotate  # type: ignore[union-attr]
    assert _problems(items, _content(items, items.modelling_mode)) == {}


# 3 · The skeleton saves alone; an unbound use does not


def test_the_skeleton_saves_alone(items: Fixture) -> None:
    skeleton = _content(items, items.skeleton)

    assert skeleton.is_abstract
    assert _problems(items, skeleton) == {}


def test_a_use_that_leaves_a_required_abstract_step_unbound_is_refused(items: Fixture) -> None:
    unbound = workflow(
        "Unbound",
        [nest("develop", items.skeleton, {"check": items.check, "review": items.review})],
    )

    problems = _problems(items, unbound)

    assert "content.steps.0.definitions" in problems
    assert "'produce'" in problems["content.steps.0.definitions"]


def test_a_binding_for_a_step_the_child_does_not_place_is_refused(items: Fixture) -> None:
    extra = workflow(
        "Extra",
        [
            nest(
                "develop",
                items.skeleton,
                {
                    "produce": items.annotate,
                    "check": items.check,
                    "review": items.review,
                    "polish": items.annotate,
                },
            )
        ],
    )

    assert "content.steps.0.definitions.polish" in _problems(items, extra)


# 4 · Different values per use


def test_each_use_keeps_its_own_count(items: Fixture) -> None:
    flat = _flat(items, items.modelling_mode)
    read = items.repository.read

    assert workflow_defaults_at(flat, "annotation.develop.examples.rank", read) == {"count": 5}
    assert workflow_defaults_at(flat, "develop.examples.rank", read) == {"count": 3}


# 5 · Parent wiring, two levels deep


def test_a_parent_wires_a_childs_declared_input_two_levels_deep(items: Fixture) -> None:
    flat = _flat(items, items.modelling_mode)

    produce = flat.step("questions.develop.produce")
    assert produce is not None
    assert produce.input_bindings["intent"] == ("intent", "comment")
    assert produce.binding_sites["intent"].within == ""
    assert produce.binding_sites["intent"].path == "steps.2.input_bindings.intent"


def test_a_run_asks_for_the_intent_once(items: Fixture) -> None:
    flat = _flat(items, items.modelling_mode)
    content = _content(items, items.modelling_mode)

    declarations = workflow_declarations(
        content.model_copy(update={"declared_inputs": None}),
        flat,
        _declarations(items, flat),
        items.repository.read,
    )

    destinations = {item.destination for item in declarations.inputs}
    assert "questions.develop.produce.intent" not in destinations
    assert "questions.develop.produce.annotations" not in destinations


# 6 · Collisions and leftovers


def test_a_second_wire_to_one_destination_is_refused(items: Fixture) -> None:
    binds_intent = items.add(
        160,
        workflow(
            "Draft with its own intent",
            [
                use("ask", items.intent),
                nest(
                    "develop",
                    items.skeleton,
                    {
                        "produce": {
                            "definition": str(items.draft),
                            "input_bindings": {"intent": {"from_step": "ask", "part": "comment"}},
                        },
                        "check": items.check,
                        "review": items.review,
                    },
                ),
            ],
            declared_inputs=[declared("intent", "develop.produce.intent", "text")],
        ),
    )
    parent = workflow(
        "Parent",
        [
            use("intent", items.intent),
            nest("questions", binds_intent, wires={"intent": ("intent", "comment")}),
        ],
    )

    assert "wired by its part already" in _refusal(items, parent)
    assert "content.steps.1.input_bindings.intent" in _problems(items, parent)


def test_a_wire_to_an_input_the_skeleton_wires_is_refused(items: Fixture) -> None:
    rewires = workflow(
        "Rewires",
        [
            use("ask", items.intent),
            nest(
                "develop",
                items.skeleton,
                {
                    "produce": {
                        "definition": str(items.annotate),
                        "input_bindings": {"examples": {"from_step": "ask", "part": "comment"}},
                    },
                    "check": items.check,
                    "review": items.review,
                },
            ),
        ],
    )

    assert "rewires" in _refusal(items, rewires)
    assert "content.steps.1.definitions.produce.input_bindings.examples" in _problems(
        items, rewires
    )


def test_a_wire_nothing_takes_is_refused(items: Fixture) -> None:
    ghost = items.add(
        161,
        workflow(
            "Ghost input",
            [
                nest(
                    "develop",
                    items.skeleton,
                    {"produce": items.draft, "check": items.check, "review": items.review},
                )
            ],
            declared_inputs=[declared("ghost", "develop.nothing.ghost", "text")],
        ),
    )
    parent = workflow(
        "Parent",
        [use("intent", items.intent), nest("q", ghost, wires={"ghost": ("intent", "comment")})],
    )

    assert "fills no step input" in _refusal(items, parent)


# 7 · Only slots


def test_a_wire_to_a_tool_parameter_is_refused(items: Fixture) -> None:
    parent = workflow(
        "Parent",
        [
            use("intent", items.intent),
            nest("examples", items.examples, wires={"count": ("intent", "comment")}),
        ],
    )

    assert "no input slot" in _refusal(items, parent)


def test_a_wire_to_a_thread_binding_input_is_refused(items: Fixture) -> None:
    subject = items.add(
        162,
        workflow(
            "Subject input",
            [
                nest(
                    "develop",
                    items.skeleton,
                    {"produce": items.draft, "check": items.check, "review": items.review},
                )
            ],
            declared_inputs=[declared("subject", "develop.produce.subject", "text")],
        ),
    )
    parent = workflow(
        "Parent",
        [use("intent", items.intent), nest("q", subject, wires={"subject": ("intent", "comment")})],
    )

    assert "no input slot" in _refusal(items, parent)


# 8 · Absence


def test_a_producer_that_requires_the_absent_examples_is_refused(items: Fixture) -> None:
    needs_examples = workflow(
        "Needs examples",
        [
            nest(
                "develop",
                items.skeleton,
                {
                    "produce": items.draft_needing_examples,
                    "check": items.check,
                    "review": items.review,
                },
            )
        ],
    )

    assert "absent" in _refusal(items, needs_examples)
    assert "content.steps.0.workflow" in _problems(items, needs_examples)


def test_an_outcome_or_a_default_on_an_absent_part_is_refused(items: Fixture) -> None:
    exporting = items.add(
        163,
        workflow(
            "Exports examples",
            SKELETON_STEPS,
            {**SKELETON_EXPORTS, "examples": ("examples", "examples")},
        ),
    )
    bound = {"produce": items.draft, "check": items.check, "review": items.review}
    on_absent = workflow(
        "Outcome on absent",
        [nest("develop", exporting, bound)],
        outcome_conditions=[{"kind": "check_passes", "step": "develop", "part": "examples"}],
    )
    defaulted = workflow(
        "Default on absent",
        [nest("develop", exporting, bound)],
        declared_inputs=[declared("count", "develop.examples.rank.count", "integer", 2)],
    )

    assert "absent" in _refusal(items, on_absent)
    assert "absent" in _refusal(items, defaulted)


def test_an_absent_export_is_left_out_and_read_only_optionally(items: Fixture) -> None:
    exporting = items.add(
        164,
        workflow(
            "Exports examples",
            SKELETON_STEPS,
            {**SKELETON_EXPORTS, "examples": ("examples", "examples")},
        ),
    )
    questions = items.add(
        165,
        workflow(
            "Draft the questions (exports examples)",
            [
                nest(
                    "develop",
                    exporting,
                    {"produce": items.draft, "check": items.check, "review": items.review},
                )
            ],
            {"questions": ("develop", "result"), "examples": ("develop", "examples")},
            declared_inputs=[declared("intent", "develop.produce.intent", "text")],
        ),
    )
    flat = _flat(items, questions)
    declarations = workflow_declarations(
        _content(items, questions), flat, _declarations(items, flat), items.repository.read
    )
    optional = workflow(
        "Reads optionally",
        [nest("q", questions), use("again", items.annotate, examples=("q", "examples"))],
    )
    required = workflow(
        "Reads it required",
        [
            nest("q", questions),
            use("again", items.draft_needing_examples, examples=("q", "examples")),
        ],
    )

    assert set(flat.exports) == {"questions"}
    assert "examples" not in {output.name for output in declarations.outputs}
    assert (
        flatten_draft(optional, items.repository.read, maximum_depth=3).step("again").input_bindings
        == {}
    )  # type: ignore[union-attr]
    assert "absent" in _refusal(items, required)


# 9 · Typed fit (E6)


def test_an_output_that_may_give_another_type_is_refused(items: Fixture) -> None:
    """The review's result may hold annotations or instance data; the check takes only
    annotations. The kinds overlap, so the old rule let it pass; D7 refuses it."""
    wide = workflow(
        "Wide review",
        [
            use("produce", items.annotate),
            use("review", items.wide_review, input=("produce", "result")),
            use("check", items.check, candidate=("review", "result")),
        ],
    )

    assert "content.steps.2.input_bindings.candidate.part" in _problems(items, wide)


def test_binding_a_review_to_an_agent_step_or_a_talk_step_anywhere_is_refused(
    items: Fixture,
) -> None:
    agent_review = workflow(
        "Agent review",
        [
            nest(
                "develop",
                items.skeleton,
                {"produce": items.annotate, "check": items.check, "review": items.annotate},
            )
        ],
    )
    talk_produce = workflow(
        "Talk producer",
        [
            nest(
                "develop",
                items.skeleton,
                {"produce": items.talk, "check": items.check, "review": items.review},
            )
        ],
    )

    assert (
        HUMAN_STEP_CLASS
        in _problems(items, agent_review)["content.steps.0.definitions.review.definition"]
    )
    assert (
        "talk step"
        in _problems(items, talk_produce)["content.steps.0.definitions.produce.definition"]
    )


# 10 · Forbidden at run time


def test_a_start_value_named_after_an_abstract_step_is_unknown(items: Fixture) -> None:
    flat = _flat(items, items.annotation_mode)
    declarations = workflow_declarations(
        _content(items, items.annotation_mode),
        flat,
        _declarations(items, flat),
        items.repository.read,
    )

    ready = readiness(
        declarations.inputs, (), {"produce": str(items.extract)}, {}, {}, types=core_types()
    )

    assert [(reason.code, reason.input) for reason in ready.reasons] == [
        (DisabledCode.UNKNOWN_INPUT, "produce")
    ]
    assert _flat(items, items.annotation_mode).step("develop.produce").step == items.annotate  # type: ignore[union-attr]


def test_an_abstract_workflow_does_not_flatten_for_a_run(items: Fixture) -> None:
    with pytest.raises(DmwError) as refused:
        _flat(items, items.skeleton)

    assert "not bound" in refused.value.message


# 12 · O3: a rule-based producer fits the extraction unit


def test_a_tool_step_that_maps_by_rules_fits_the_extraction_unit(items: Fixture) -> None:
    by_agent = items.extraction_unit(items.extract, 150)
    by_rules = items.extraction_unit(items.map_by_rules, 151)
    by_text = items.extraction_unit(items.text_tool_step, 152)

    assert _problems(items, _content(items, by_agent)) == {}
    assert _problems(items, _content(items, by_rules)) == {}
    problems = _problems(items, _content(items, by_text))
    assert "content.steps.0.workflow" in problems
    assert "candidate" in problems["content.steps.0.workflow"]


# 13 · Versions


def test_an_export_of_a_part_the_bound_definition_lacks_is_refused(items: Fixture) -> None:
    """D4 (Sol r1 S2): a skeleton exports `produce.result`; bound to a person step that gives
    only `comment`, the export reads nothing, so the binding Workflow is refused."""
    exporting = items.add(
        171,
        workflow(
            "Exports the product",
            [abstract("produce", [STEP_CLASS])],
            {"result": ("produce", "result")},
        ),
    )
    commenting = workflow(
        "Binds a comment", [nest("develop", exporting, {"produce": items.intent})]
    )
    annotating = workflow(
        "Binds annotations", [nest("develop", exporting, {"produce": items.annotate})]
    )

    problems = _problems(items, commenting)

    assert "has no part 'result'" in problems["content.steps.0.workflow"]
    assert _problems(items, annotating) == {}


def test_a_new_skeleton_version_leaves_the_pinned_one_unchanged(items: Fixture) -> None:
    before = _flat(items, items.annotation_mode)
    rewired_check = abstract("check", [TOOL_STEP_CLASS], candidate=("produce", "answer"))
    items.add(
        170,
        workflow(
            "Develop a result",
            [*SKELETON_STEPS[:2], rewired_check, SKELETON_STEPS[3]],
            SKELETON_EXPORTS,
        ),
    )

    assert _flat(items, items.annotation_mode) == before


# 14 · Nested outcomes


def test_an_outcome_on_a_nested_export_reads_the_inner_step(items: Fixture) -> None:
    flat = _flat(items, items.modelling_mode)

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
    flat = _flat(items, items.modelling_mode)
    draft = flat.step("questions.develop.produce")
    plans = {
        plan.key: plan
        for plan in step_plans(
            flat, _declarations(items, flat), {}, NOTHING_RAN, types=core_types()
        )
    }

    assert draft is not None
    assert draft.input_bindings["annotations"] == ("annotation.develop.review", "result")
    sources = {
        item.declaration.name: item.source for item in plans["questions.develop.produce"].inputs
    }
    assert sources["intent"] is ValueSource.WIRED_PENDING
    assert sources["annotations"] is ValueSource.WIRED_PENDING
    competency = _flat(items, items.competency_questions)
    assert competency.step("questions.develop.produce").input_bindings["intent"] == (
        "intent",
        "comment",
    )  # type: ignore[union-attr]
    assert _problems(items, _content(items, items.competency_questions)) == {}


def test_a_plain_nested_workflow_keeps_its_flat_plan(items: Fixture) -> None:
    """Compatibility: a Workflow that uses none of E1's fields flattens as before."""
    repository = support.Repository()
    _prepare, main = support.pipeline(repository)

    flat = flatten_workflow(main, repository.read, maximum_depth=3)

    assert [step.key for step in flat.steps] == ["prepare.expand", "again"]
    assert flat.steps[1].input_bindings == {"units": ("prepare.expand", "expanded")}
    assert all(step.abstract is None for step in flat.steps)
    assert items is not None
