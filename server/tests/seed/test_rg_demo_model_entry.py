"""RG's Demo 1, "Model a new regest entry (demo)" (`rg-demo-examples/items/workflows/`): the
TBox demo Johannes asked for on 3 Nov 2026, 21:41 ("tbox creation on a new regesta … including a
review step") and 22:02 ("The mroe we reuse the better, the less new stuff has to be invented
… no extra sueless redundant buttons or actuions that need taking for the human"), and on 4 Nov,
06:51: "It absolutely needs to land that only the very last gate for the datamodel merge waits
for a curator" and "for results the annotation view is a must with the spans".

Design note DS-2 (package demo-schemas): it is RG content derived from the library's
"Modelling mode: annotate and model", runs the library's own step versions, and leaves out what
cannot run for RG: "Match equivalent terms" (the connector's embedding LLM), both "Select
similar examples" (no RG example carries `modelling`) and the person step "Describe the research
intent", whose question moves to the start form (DS-2.1). Since 4 Nov one change set carries
everything to one person stop: the questions' and annotations' reviews are gone, the questions'
part is named by its draft and consolidate steps, and the final review is an RG step derived
from the library's that also shows the annotations, their check and the question flags. No RG
text is in this file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from dmw.content.process.steps import HumanStepDefinition, StepContent
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.workflows import InputBinding, StepUse, SubWorkflowUse, WorkflowContent
from tests.seed.annual_reports_files import definitions_of, loaded_items

SEEDS: Final = Path(__file__).resolve().parents[2] / "seed"
DEMO_ITEMS: Final = SEEDS / "rg" / "rg-derived" / "rg-demo-examples" / "items"
LIBRARY_ITEMS: Final = SEEDS / "library" / "items"
DEMO_1: Final = "01a1a349-8fbc-72d2-abd5-ec8efddce73d"
MODELLING: Final = "01a15806-d722-75c5-a78e-28ba8305c95a"
"""The library's "Modelling mode: annotate and model"."""
ANNOTATION_PART: Final = "01a1a0df-4f92-7311-89c3-39c8e93fc9df"
"""The library's "Annotation mode: annotate the entry (part)", which it nests."""
QUESTIONS_PART: Final = "01a19d9d-f145-73fd-a634-177c6cf5f293"
"""The library's "Draft and consolidate the questions", which it nests."""
DEMO_REVIEW: Final = "01a1a523-2a46-7736-a333-b5d58656ecf6"
"""RG's "Review the change (demo)", derived from the library's "Review the change"."""
MERGE_TOOL: Final = "builtin:merge_change_set@1"
LEFT_OUT: Final = {"equivalent_terms", "examples"}
"""DS-2 rows 5 and 7: "Match equivalent terms" and "Select similar examples"."""
LEFT_OUT_OF_THE_ANNOTATION_PART: Final = {"intent", "examples", "review_annotations"}
"""DS-2.1, row 7, and since 4 Nov the annotations' review: one person stop only."""
KEPT_OF_THE_QUESTIONS_PART: Final = ("draft", "consolidate")
"""Its check and its review go: the final check covers the questions, the final review decides."""


def _workflow(layer: Path, item_id: str) -> WorkflowContent:
    [flow] = [
        content
        for reference, content in definitions_of(loaded_items(layer)).items()
        if isinstance(content, WorkflowContent) and str(reference.item_id) == item_id
    ]
    return flow


def _pins(flow: WorkflowContent) -> dict[str, str]:
    """Each placement's key and the version it runs."""
    return {
        use.key: use.step if isinstance(use, StepUse) else use.workflow
        for use in flow.steps
        if isinstance(use, StepUse | SubWorkflowUse)
    }


def _uses(flow: WorkflowContent) -> dict[str, StepUse]:
    uses = {use.key: use for use in flow.steps if isinstance(use, StepUse)}
    assert len(uses) == len(flow.steps), "Demo 1 nests no Workflow: every placement is a step"
    return uses


def _definitions() -> dict[str, StepContent]:
    return {
        str(reference): content
        for reference, content in definitions_of(loaded_items(LIBRARY_ITEMS, DEMO_ITEMS)).items()
        if isinstance(content, StepContent)
    }


def _wire(step: str, part: str) -> InputBinding:
    return InputBinding(from_step=step, part=part)


def test_demo_1_runs_the_library_modelling_steps_in_their_order() -> None:
    demo = _workflow(DEMO_ITEMS, DEMO_1)
    root = _workflow(LIBRARY_ITEMS, MODELLING)
    annotation, questions = (
        _pins(_workflow(LIBRARY_ITEMS, ANNOTATION_PART)),
        _pins(_workflow(LIBRARY_ITEMS, QUESTIONS_PART)),
    )
    root_pins = _pins(root)
    assert [str(reference).split("@")[0] for reference in demo.derived_from or ()] == [MODELLING]
    assert root_pins["annotation"].startswith(ANNOTATION_PART)
    assert root_pins["questions"].startswith(QUESTIONS_PART)

    expected: dict[str, str] = {}
    for key, pin in root_pins.items():
        if key == "annotation":
            expected |= {
                k: p for k, p in annotation.items() if k not in LEFT_OUT_OF_THE_ANNOTATION_PART
            }
        elif key == "questions":
            expected |= {k: questions[k] for k in KEPT_OF_THE_QUESTIONS_PART}
        elif key not in LEFT_OUT:
            expected[key] = pin
    pins = _pins(demo)
    assert list(pins) == list(expected), "the library's order, nothing new"
    assert {key: pin for key, pin in pins.items() if key != "review"} == {
        key: pin for key, pin in expected.items() if key != "review"
    }, "every step but the final review at the library's version, no RG copy"
    review = _definitions()[pins["review"]].definition
    assert pins["review"].startswith(DEMO_REVIEW)
    assert [str(source) for source in review.derived_from or ()] == [root_pins["review"]], (
        "the final review derives from the library's at the version its Modelling mode runs"
    )


def test_the_start_form_asks_for_the_entry_once_and_the_intent_once() -> None:
    """DS-2.1: one subject and one research intent, nothing else; the subject fills the first
    step, which reads the entry, so the app offers the Workflow from an entry (F123). A
    Workflow input fills one step input, so the intent goes to the step that decides the
    change; the annotation step's intent slot stays unwired."""
    demo = _workflow(DEMO_ITEMS, DEMO_1)
    declared = {item.name: item for item in demo.declared_inputs or ()}
    assert list(declared) == ["subject", "intent"]
    assert declared["subject"].destination == f"{demo.steps[0].key}.subject"
    assert declared["intent"].required
    assert declared["intent"].destination == "propose.intent"
    # "Stop before agent steps" starts on in a Run of a Workflow marked not proven (O4): a
    # stop before each of its agent steps the demo does not ask for.
    assert demo.proven is not False
    names = [demo.name, *(t.name for t in (demo.translations or {}).values())]
    assert all("demo" in str(name).lower() for name in names), names


def test_only_the_final_review_waits_for_a_person() -> None:
    """Johannes, 4 Nov 06:51: "only the very last gate for the datamodel merge waits for a
    curator"."""
    demo = _workflow(DEMO_ITEMS, DEMO_1)
    definitions = _definitions()
    people = [
        key
        for key, use in _uses(demo).items()
        if isinstance(definitions[use.step].definition, HumanStepDefinition)
    ]
    assert people == ["review"]
    review = definitions[_uses(demo)["review"].step].definition
    assert isinstance(review, HumanStepDefinition)
    assert review.response.kind == "review_change_set"


def test_the_final_review_shows_the_annotations_their_check_and_the_question_flags() -> None:
    """Johannes, 4 Nov 06:51: "for results the annotation view is a must with the spans". The
    curator sees what the model rests on beside the change it proposes: the entry's annotations,
    the check of their spans, and the coverage step's flags on the questions."""
    demo = _workflow(DEMO_ITEMS, DEMO_1)
    review = _uses(demo)["review"]
    assert review.input_bindings == {
        "change_set": _wire("propose", "result"),
        "annotations": _wire("annotate", "result"),
        "annotation_check": _wire("check_annotations", "report"),
        "question_flags": _wire("coverage", "report"),
    }
    definition = _definitions()[review.step].definition
    assert isinstance(definition, HumanStepDefinition)
    accepted = {
        name: tuple(str(kind) for kind in slot.accepts) for name, slot in definition.inputs.items()
    }
    assert accepted == {
        "change_set": ("change_set",),
        "annotations": ("annotations",),
        "annotation_check": ("check_report",),
        "question_flags": ("check_report",),
    }
    assert [name for name, slot in definition.inputs.items() if slot.required] == ["change_set"]


def test_one_change_set_carries_everything_and_nothing_merges_before_the_review() -> None:
    """The drafted questions open the change set; the model, the annotation set and the
    coverage record are commits on it; the final check reads it whole; only the step after the
    final review merges, what the review decided."""
    demo = _workflow(DEMO_ITEMS, DEMO_1)
    uses = _uses(demo)
    keys = list(uses)
    assert uses["propose"].input_bindings["reviewed_questions"] == _wire(
        "consolidate", "consolidated"
    )
    assert uses["save"].input_bindings["change_set"] == _wire("propose", "result")
    assert uses["coverage"].input_bindings["candidates"] == _wire("save", "change_set")
    assert uses["check"].input_bindings["change_set"] == _wire("coverage", "consolidated")
    definitions = _definitions()
    merging = [
        key
        for key, use in uses.items()
        if isinstance(tool := definitions[use.step].definition, ToolStepDefinition)
        and str(tool.tool) == MERGE_TOOL
    ]
    assert merging == ["merge"]
    assert keys.index("merge") == keys.index("review") + 1 == len(keys) - 1
    assert uses["merge"].input_bindings == {"change_set": _wire("review", "result")}
    conditions = {(c.kind, c.step) for c in demo.outcome_conditions or ()}
    assert conditions == {("check_passes", "check"), ("change_set_merged", "review")}
