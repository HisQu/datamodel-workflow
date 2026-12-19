"""The take-over tool's output (his 19 Dec 12:20 word): the moves module B plans are staged as
one new change set that the output check of a tool's `change_set` accepts, whatever the moved
items hold. On the shipped library's "Edit an item" Workflow, which records no lineage
(`derived_from` null)."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.edit_operations import ReplaceItem
from dmw.content.public.definitions import parse_definition
from dmw.content.public.process import ValueKind
from dmw.content.public.project import ProjectItemKind, output_value_problems
from dmw.content.public.services import DependentMove, DependentMoves, TakenOver
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.services.tool_turns.take_over_tool import staged_take_over

EDIT_AN_ITEM: Final = (
    Path(__file__).resolve().parents[4]
    / "seed"
    / "library"
    / "items"
    / "workflows"
    / "edit-an-item.json"
)


def test_a_moved_workflow_without_lineage_is_a_change_set_output_the_check_accepts() -> None:
    stored = parse_definition(EDIT_AN_ITEM.read_bytes())
    assert isinstance(stored.content, WorkflowContent)
    assert stored.content.derived_from is None
    held = GitObjectId.parse("1" * 40)
    moved = DependentMoves(
        head=GitObjectId.parse("2" * 40),
        moves=(
            DependentMove(
                kind=ProjectItemKind.WORKFLOW,
                name=stored.content.name,
                moved_from=VersionRef(stored.item_id, held),
                moved_to=VersionRef(stored.item_id, GitObjectId.parse("3" * 40)),
            ),
        ),
        edits=(ReplaceItem(item_id=stored.item_id, content=stored.content, based_on=held),),
    )

    value = staged_take_over(TakenOver(name="Edit an item", moves=moved, upstream=None))

    assert output_value_problems(ValueKind.CHANGE_SET, value) == ()
