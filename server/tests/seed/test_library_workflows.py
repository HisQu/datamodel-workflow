"""The DMW library's Workflows finish their job (W-03, PK-6; ADR-0026 slice 2f, DR-D-02,
DR-D-11, DR-D-13, Q-D2).

A change set a library Workflow's step proposes is checked, reviewed and merged in the same
Workflow: `run_checks → review_change_set → merge_change_set` after the step that proposes
it, so no proposing step comes after that tail. The review reads the change set from a step
that proposed it, the step a send-back makes due again (`_producing_step` in
`change_set_reviews.py`). Every Workflow has a main step; every step is placed in a library
Workflow or retired (a talk is placed by a Thread, F105); no person step waits for a start,
as a person's step costs nothing. Each rule's exceptions are listed with their reason; the
lists only shrink.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.step_responses import ProposeChangeResponse, ReviewChangeSetResponse
from dmw.content.process.steps import (
    AgentStepDefinition,
    ChangeSetOutput,
    HumanStepDefinition,
    StepContent,
)
from dmw.content.process.talk_steps import TalkStepDefinition
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.workflows import StepStart, StepUse, WorkflowContent, WorkflowRole
from tests.seed.annual_reports_files import loaded_items

if TYPE_CHECKING:
    from dmw.content.process.steps import StepDefinition

LIBRARY_ITEMS: Final = Path(__file__).resolve().parents[2] / "seed" / "library" / "items"
RUN_CHECKS: Final = "builtin:run_checks@1"
MERGE_CHANGE_SET: Final = "builtin:merge_change_set@1"
TAIL: Final = ("run_checks", "review_change_set", "merge_change_set")
WITHOUT_TAIL: Final = {
    "Ingest text documents": (
        TAIL,
        "a corpus import: curators decide it on the import review until imports run as "
        "Workflows end to end (W-43)",
    ),
    "Update the corpus from document records": (TAIL, "a corpus import, as above (W-43)"),
    "Edit an item": (
        ("run_checks",),
        "a person's edit: the editor checks the draft before it saves, and every head is "
        "checked (content.md D-13); a step running the whole check again only adds a wait",
    ),
}
"""Workflows whose change sets lack part of the tail, with the parts they lack and why."""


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
    """The step proposes a change set: an agent's change-set output, a tool's proposal or a
    person's edit."""
    match definition:
        case AgentStepDefinition(output=ChangeSetOutput()):
            return True
        case ToolStepDefinition(propose=propose):
            return propose is not None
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


def test_every_proposed_change_set_is_checked_reviewed_and_merged_in_its_workflow() -> None:
    steps, workflows = _library()
    missing: dict[str, tuple[str, ...]] = {}
    unreviewable: list[str] = []
    for workflow in workflows:
        placed = _placed(workflow)
        parts = [_tail_part(steps[item_id]) for _, item_id in placed]
        proposing = {use.key for use, item_id in placed if _proposes(steps[item_id])}
        for index, (_, item_id) in enumerate(placed):
            if not _proposes(steps[item_id]):
                continue
            lacking = _lacking_after(parts, index)
            if lacking:
                missing[workflow.name] = lacking
        for use, item_id in placed:
            binding = use.input_bindings.get("change_set")
            if _tail_part(steps[item_id]) == "review_change_set" and (
                binding is None or binding.from_step not in proposing
            ):
                unreviewable.append(f"{workflow.name}: {use.key}")

    assert missing == {name: lacking for name, (lacking, _) in WITHOUT_TAIL.items()}
    assert unreviewable == [], "a review reads the change set of a step a send-back reaches"


def test_every_workflow_has_a_main_step_and_no_person_step_waits_for_a_start() -> None:
    steps, workflows = _library()
    without_main = [
        workflow.name
        for workflow in workflows
        if all(use.role is not WorkflowRole.MAIN for use in workflow.steps)
    ]
    waiting = [
        f"{workflow.name}: {use.key}"
        for workflow in workflows
        for use, item_id in _placed(workflow)
        if isinstance(steps[item_id], HumanStepDefinition) and use.start is StepStart.ON_REQUEST
    ]

    assert without_main == []
    assert waiting == []


def test_every_step_is_placed_in_a_library_workflow() -> None:
    steps, workflows = _library()
    placed = {item_id for workflow in workflows for _, item_id in _placed(workflow)}
    unplaced = sorted(
        definition.name
        for item_id, definition in steps.items()
        if item_id not in placed and not isinstance(definition, TalkStepDefinition)
    )

    assert unplaced == []
