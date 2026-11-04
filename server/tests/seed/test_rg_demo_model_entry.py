"""RG's Demo 1, "Model a new regest entry (demo)" (`rg-demo-examples/items/workflows/`): the
TBox demo Johannes asked for on 3 Nov 2026, 21:41 ("tbox creation on a new regesta … including a
review step") and 22:02 ("The mroe we reuse the better, the less new stuff has to be invented
… no extra sueless redundant buttons or actuions that need taking for the human").

Design note DS-2 (package demo-schemas): it is RG content derived from the library's
"Modelling mode: annotate and model (new)", runs the library's own step and Workflow versions,
names the annotation part's three steps directly, and leaves out what cannot run for RG
tonight: "Match equivalent terms" (the connector's embedding LLM), both "Select similar
examples" (no RG example carries `modelling`) and the person step "Describe the research
intent", whose question moves to the start form (DS-2.1). No RG text is in this file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from dmw.content.process.workflows import StepUse, SubWorkflowUse, WorkflowContent
from tests.seed.annual_reports_files import definitions_of, loaded_items

SEEDS: Final = Path(__file__).resolve().parents[2] / "seed"
DEMO_ITEMS: Final = SEEDS / "rg" / "rg-derived" / "rg-demo-examples" / "items"
LIBRARY_ITEMS: Final = SEEDS / "library" / "items"
DEMO_1: Final = "01a1a349-8fbc-72d2-abd5-ec8efddce73d"
MODELLING_NEW: Final = "01a15806-d722-75c5-a78e-28ba8305c95a"
"""The library's "Modelling mode: annotate and model (new)"."""
ANNOTATION_PART: Final = "01a1a0df-4f92-7311-89c3-39c8e93fc9df"
"""The library's "Annotation mode: annotate the entry (part)", which it nests."""
LEFT_OUT: Final = {"equivalent_terms", "examples"}
"""DS-2 rows 5 and 7: "Match equivalent terms" and "Select similar examples"."""
LEFT_OUT_OF_THE_PART: Final = {"intent", "examples"}
"""DS-2.1 and row 7: the person step "Describe the research intent" and the examples."""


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


def test_demo_1_runs_the_library_modelling_steps_without_the_ones_it_leaves_out() -> None:
    demo = _workflow(DEMO_ITEMS, DEMO_1)
    root = _workflow(LIBRARY_ITEMS, MODELLING_NEW)
    part = _workflow(LIBRARY_ITEMS, ANNOTATION_PART)
    root_pins, part_pins = _pins(root), _pins(part)
    assert [str(reference).split("@")[0] for reference in demo.derived_from or ()] == [
        MODELLING_NEW
    ]
    assert root_pins["annotation"].startswith(ANNOTATION_PART)

    expected: list[str] = []
    for key in root_pins:
        if key == "annotation":
            expected.extend(k for k in part_pins if k not in LEFT_OUT_OF_THE_PART)
        elif key not in LEFT_OUT:
            expected.append(key)
    assert list(_pins(demo)) == expected, "the library's order, nothing new"
    library_pins = {**part_pins, **root_pins}
    assert {key: library_pins[key] for key in expected} == _pins(demo), (
        "every step and the questions' Workflow at the library's version, no RG copy"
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
