"""Spec: ADR-0043 acceptance, validation (E1, E6; built provisionally, awaiting acceptance):
the skeleton saves alone and its uses bind what it leaves abstract (B-1 to B-3); a parent fills
only open slots and every wire it writes is taken (B-4 to B-7); absence propagates; every wire
fits by ADR-0032 D7; a rule-based producer fits the extraction unit (O3). Pure; fictional
items (D10)."""

from __future__ import annotations

import pytest

from dmw.content.process.declarations.workflow_declarations import workflow_declarations
from dmw.content.process.flattening import (
    flatten_draft,
)
from dmw.content.process.vocabulary_types import STEP_CLASS
from tests.content.process.abstract_step_fixtures import (
    HUMAN_STEP_CLASS,
    SKELETON_EXPORTS,
    SKELETON_STEPS,
    Fixture,
    abstract,
    content_of,
    declarations_of,
    declared,
    flat_of,
    nest,
    problems_of,
    refusal_of,
    use,
    workflow,
)


@pytest.fixture
def items() -> Fixture:
    return Fixture()


# 3 · The skeleton saves alone; an unbound use does not


def test_the_skeleton_saves_alone(items: Fixture) -> None:
    skeleton = content_of(items, items.skeleton)

    assert skeleton.is_abstract
    assert problems_of(items, skeleton) == {}


def test_a_use_that_leaves_a_required_abstract_step_unbound_is_refused(items: Fixture) -> None:
    unbound = workflow(
        "Unbound",
        [nest("develop", items.skeleton, {"check": items.check, "review": items.review})],
    )

    problems = problems_of(items, unbound)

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

    assert "content.steps.0.definitions.polish" in problems_of(items, extra)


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

    assert "wired by its part already" in refusal_of(items, parent)
    assert "content.steps.1.input_bindings.intent" in problems_of(items, parent)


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

    assert "rewires" in refusal_of(items, rewires)
    assert "content.steps.1.definitions.produce.input_bindings.examples" in problems_of(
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

    assert "fills no step input" in refusal_of(items, parent)


# 7 · Only slots


def test_a_wire_to_a_tool_parameter_is_refused(items: Fixture) -> None:
    parent = workflow(
        "Parent",
        [
            use("intent", items.intent),
            nest("examples", items.examples, wires={"count": ("intent", "comment")}),
        ],
    )

    assert "no input slot" in refusal_of(items, parent)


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

    assert "no input slot" in refusal_of(items, parent)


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

    assert "absent" in refusal_of(items, needs_examples)
    assert "content.steps.0.workflow" in problems_of(items, needs_examples)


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

    assert "absent" in refusal_of(items, on_absent)
    assert "absent" in refusal_of(items, defaulted)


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
    flat = flat_of(items, questions)
    declarations = workflow_declarations(
        content_of(items, questions), flat, declarations_of(items, flat), items.repository.read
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
    again = flatten_draft(optional, items.repository.read, maximum_depth=3).step("again")
    assert again is not None
    assert again.input_bindings == {}
    assert "absent" in refusal_of(items, required)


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

    assert "content.steps.2.input_bindings.candidate.part" in problems_of(items, wide)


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
        in problems_of(items, agent_review)["content.steps.0.definitions.review.definition"]
    )
    assert (
        "talk step"
        in problems_of(items, talk_produce)["content.steps.0.definitions.produce.definition"]
    )


# 12 · O3: a rule-based producer fits the extraction unit


def test_a_tool_step_that_maps_by_rules_fits_the_extraction_unit(items: Fixture) -> None:
    by_agent = items.extraction_unit(items.extract, 150)
    by_rules = items.extraction_unit(items.map_by_rules, 151)
    by_text = items.extraction_unit(items.text_tool_step, 152)

    assert problems_of(items, content_of(items, by_agent)) == {}
    assert problems_of(items, content_of(items, by_rules)) == {}
    problems = problems_of(items, content_of(items, by_text))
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

    problems = problems_of(items, commenting)

    assert "has no part 'result'" in problems["content.steps.0.workflow"]
    assert problems_of(items, annotating) == {}
