"""A seed's proposals keep their declared items (workflow-names design WN-3f, with the design
lead's change A of 4 Nov): with `exact_items`, the name rule doesn't run, so a replay
reproduces the past exactly. Fictional texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import (
    HumanStepDefinition,
    StepContent,
    TextResponse,
    WorkflowContent,
)
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.ids import ItemId, ProjectId, UserId
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView

pytestmark = pytest.mark.asyncio

AUTHOR: Final = UserId.generate()
CHECK_STEP: Final = StepContent(
    kind="step",
    definition=HumanStepDefinition(
        kind="human",
        name="Check the list",
        description="A participant checks a fictional list.",
        instructions="Check the fictional list and comment.",
        inputs={},
        response=TextResponse(kind="text"),
    ),
)


def _workflow(name: str, step: str) -> WorkflowContent:
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": name,
            "description": "A fictional Workflow.",
            "structure": {"kind": "sequence"},
            "exports": {},
            "steps": [
                {
                    "key": "check",
                    "step": step,
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                }
            ],
            "derived_from": None,
        }
    )


async def _merged(content: ContentModule, project: ProjectId, edit: CreateItem) -> ChangeSetView:
    view = await content.project_change_sets.propose_change_set(
        project_id=project, title="Base", edits=[edit], actor=AUTHOR, admit_pins=admit_any_pins
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    return view


async def test_exact_items_keep_declared_workflows_and_skip_the_name_rules_problems(
    content_module: ContentModule,
) -> None:
    """Spec: WN-3f, a seed load marks its proposals exact: declared IDs are kept, a new
    Workflow under a held name stays a new item, and two new ones with one name, which the
    rule refuses (WN-3e), are written as declared (change A)."""
    project = ProjectId.generate()
    (step,) = (await _merged(content_module, project, CreateItem(CHECK_STEP))).diff.items
    assert step.new is not None
    held = (
        await _merged(content_module, project, CreateItem(_workflow("Check", str(step.new))))
    ).diff
    declared = (ItemId.generate(), ItemId.generate())

    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="A recorded state",
        edits=[CreateItem(_workflow("check", str(step.new)), item_id) for item_id in declared],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
        exact_items=True,
    )

    workflows = [item for item in view.diff.items if item.kind is ProjectItemKind.WORKFLOW]
    assert {(item.item_id, item.change) for item in workflows} == {
        (declared[0], FileChangeKind.ADDED),
        (declared[1], FileChangeKind.ADDED),
    }
    assert held.items[0].item_id not in {item.item_id for item in workflows}
