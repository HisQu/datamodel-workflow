"""The DMW library's Workflows finish their job (W-03, PK-6; ADR-0026 slice 2f, DR-D-02,
DR-D-11, DR-D-13, Q-D2).

A change set a library Workflow's step proposes is checked, reviewed and merged in the same
Workflow: `run_checks → review_change_set → merge_change_set` after the step that proposes
it, so no proposing step comes after that tail. The review reads the change set from a step
that proposed it, the step a send-back makes due again (`_producing_step` in
`change_set_reviews.py`). Every step is placed in a library Workflow or retired (a talk is
placed by a Thread, F105); no person step waits for a start, as a person's step costs
nothing. That every Workflow has a main step is process shape PS-15's, tested with it. Each
rule's exceptions are listed with their reason; the lists only shrink.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.flattening import flatten_workflow
from dmw.content.process.step_responses import ProposeChangeResponse, ReviewChangeSetResponse
from dmw.content.process.steps import (
    AgentStepDefinition,
    ChangeSetOutput,
    HumanStepDefinition,
    StepContent,
)
from dmw.content.process.talk_steps import TalkStepDefinition
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.workflows import (
    AbstractStepUse,
    StepStart,
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
)
from dmw.kernel.refs import VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import BUILTIN_TOOLS
from tests.seed.annual_reports_files import definitions_of, loaded_items

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.workflows import InputBinding

LIBRARY_ITEMS: Final = Path(__file__).resolve().parents[2] / "seed" / "library" / "items"
RUN_CHECKS: Final = "builtin:run_checks@1"
MERGE_CHANGE_SET: Final = "builtin:merge_change_set@1"
OPENING_TOOLS: Final = frozenset(
    str(reference) for reference, tool in BUILTIN_TOOLS.items() if tool.opens_change_set
)
TAIL: Final = ("run_checks", "review_change_set", "merge_change_set")
WITHOUT_TAIL: Final = {
    "Ingest text documents": (
        TAIL,
        "a corpus import: curators decide it on the import review until imports run as "
        "Workflows end to end (W-43)",
    ),
    "Update the corpus from document records": (TAIL, "a corpus import, as above (W-43)"),
    "Improve the segmentation": (
        TAIL,
        "a corpus import and its rules: its merge step merges both as the person who answered "
        "the findings, by the project's merge rules, or both wait for a curator",
    ),
    "Edit an item": (
        ("run_checks",),
        "a person's edit: the editor checks the draft before it saves, and every head is "
        "checked (content.md D-13); a step running the whole check again only adds a wait",
    ),
    "Draft and consolidate the questions": (
        ("review_change_set", "merge_change_set"),
        "a sub-Workflow (workflow redesign D6): its parents review and merge its change set, "
        "Draft competency questions with the curators' review and merge, Modelling mode "
        "together with the model",
    ),
}
"""Workflows whose change sets lack part of the tail, with the parts they lack and why."""
UNPLACED: Final = {
    "Plan the model change": (
        "Modelling mode places it again on request when D2 lands (O4's pull execution); the "
        "sweep of 3 Nov moved Modelling mode to its redesigned version, which has no plan yet"
    ),
    "Assess the result": "as Plan the model change, until D2",
}
"""Steps no current library Workflow places, and why."""
UNREVIEWABLE: Final = {
    "Annotation mode: annotate the entry: review": (
        "the curator's review reads the change set save made, so a send-back reruns save on "
        "that same set; the curator changes the annotations through Talk, which reaches "
        "annotate through save (talk_turns.reviewed_agent_turn; D6 (b), Johannes 4 Nov 06:51). "
        "Removed when a send-back follows Talk's trace (`_producing_step`, the review part's "
        "owner)"
    ),
}
"""Reviews whose change set no send-back can make anew, with why and when that ends."""


def _library() -> tuple[dict[str, StepDefinition], tuple[WorkflowContent, ...]]:
    steps: dict[str, StepDefinition] = {}
    workflows: list[WorkflowContent] = []
    for item in loaded_items(LIBRARY_ITEMS):
        if not isinstance(item.version, ProcessItemVersion):
            continue
        content = item.version.content
        if isinstance(content, StepContent):
            steps[str(item.version.reference.item_id)] = content.definition
        elif isinstance(content, WorkflowContent):
            workflows.append(content)
    return steps, tuple(workflows)


def _proposes(definition: StepDefinition) -> bool:
    """The step proposes a change set: an agent's change-set output, a tool's proposal or the
    change set a built-in opens itself, or a person's edit."""
    match definition:
        case AgentStepDefinition(output=ChangeSetOutput()):
            return True
        case ToolStepDefinition(propose=propose, tool=tool):
            return propose is not None or str(tool) in OPENING_TOOLS
        case HumanStepDefinition(response=ProposeChangeResponse()):
            return True
        case _:
            return False


def _tail_part(definition: StepDefinition) -> str | None:
    match definition:
        case ToolStepDefinition(tool=tool) if str(tool) == RUN_CHECKS:
            return "run_checks"
        case HumanStepDefinition(response=ReviewChangeSetResponse()):
            return "review_change_set"
        case ToolStepDefinition(tool=tool) if str(tool) == MERGE_CHANGE_SET:
            return "merge_change_set"
        case _:
            return None


def _lacking_after(parts: list[str | None], index: int) -> tuple[str, ...]:
    """The parts of the tail that don't follow position `index` in their order."""
    lacking: list[str] = []
    position = index
    for part in TAIL:
        found = next((at for at in range(position + 1, len(parts)) if parts[at] == part), None)
        if found is None:
            lacking.append(part)
        else:
            position = found
    return tuple(lacking)


def _placed(workflow: WorkflowContent) -> list[tuple[StepUse, str]]:
    return [(use, use.step.split("@")[0]) for use in workflow.steps if isinstance(use, StepUse)]


@cache
def _definitions() -> dict[VersionRef, ProcessContent]:
    return definitions_of(loaded_items(LIBRARY_ITEMS))


def _exported_by_a_proposing_step(workflow: WorkflowContent, binding: InputBinding) -> bool:
    """`binding` reads a sub-Workflow's export that a proposing inner step gives, resolved as
    the engine flattens it (P-13), so a send-back reaches that step."""
    use = next((use for use in workflow.steps if use.key == binding.from_step), None)
    if not isinstance(use, SubWorkflowUse):
        return False
    definitions = _definitions()
    flat = flatten_workflow(
        VersionRef.parse(use.workflow), definitions.get, maximum_depth=len(definitions)
    )
    exported = flat.exports.get(binding.part)
    inner = None if exported is None else flat.step(exported[0])
    return inner is not None and _proposes(inner.definition)


def test_every_proposed_change_set_is_checked_reviewed_and_merged_in_its_workflow() -> None:
    steps, workflows = _library()
    missing: dict[str, tuple[str, ...]] = {}
    unreviewable: list[str] = []
    for workflow in workflows:
        placed = _placed(workflow)
        parts = [_tail_part(steps[item_id]) for _, item_id in placed]
        proposing = {use.key for use, item_id in placed if _proposes(steps[item_id])}
        # An abstract step (ADR-0043): what fills it is fitted to the slots its parts feed (D6),
        # so a review that reads its change set reads the proposing step a send-back reaches.
        proposing |= {use.key for use in workflow.steps if isinstance(use, AbstractStepUse)}
        for index, (_, item_id) in enumerate(placed):
            if not _proposes(steps[item_id]):
                continue
            lacking = _lacking_after(parts, index)
            if lacking:
                missing[workflow.name] = lacking
        for use, item_id in placed:
            binding = use.input_bindings.get("change_set")
            if _tail_part(steps[item_id]) == "review_change_set" and (
                binding is None
                or (
                    binding.from_step not in proposing
                    and not _exported_by_a_proposing_step(workflow, binding)
                )
            ):
                unreviewable.append(f"{workflow.name}: {use.key}")

    assert missing == {name: lacking for name, (lacking, _) in WITHOUT_TAIL.items()}
    assert sorted(unreviewable) == sorted(UNREVIEWABLE), (
        "a review reads the change set of a step a send-back reaches"
    )
    assert all(reason.strip() for reason in UNREVIEWABLE.values())


def test_no_person_step_waits_for_a_start() -> None:
    steps, workflows = _library()
    waiting = [
        f"{workflow.name}: {use.key}"
        for workflow in workflows
        for use, item_id in _placed(workflow)
        if isinstance(steps[item_id], HumanStepDefinition) and use.start is StepStart.ON_REQUEST
    ]

    assert waiting == []


def test_every_step_is_placed_in_a_library_workflow() -> None:
    steps, workflows = _library()
    placed = {item_id for workflow in workflows for _, item_id in _placed(workflow)}
    unplaced = sorted(
        definition.name
        for item_id, definition in steps.items()
        if item_id not in placed and not isinstance(definition, TalkStepDefinition)
    )

    assert unplaced == sorted(UNPLACED)
    assert all(reason.strip() for reason in UNPLACED.values())
