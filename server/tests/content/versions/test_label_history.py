"""The label fold and F33's choice, pure (ADR-0033 D1 to D4, built provisionally)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.versions.item_changes import BumpProposal
from dmw.content.versions.label_history import HistoryStep, ItemStep, LabelIndex
from dmw.content.versions.reasons import ChangeReason
from dmw.content.versions.semantic_versions import SemanticVersion, VersionBump
from dmw.content.versions.update_or_derive import (
    UpdateUnavailable,
    WorkflowEdit,
    workflow_edit_choice,
)
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId

ITEM: Final = ItemId.generate()
BLOB_A: Final = GitObjectId("a" * 40)
BLOB_B: Final = GitObjectId("b" * 40)
REWORDED: Final = BumpProposal(VersionBump.MINOR, (ChangeReason.PROMPT_TEXT_CHANGED,))


def _step(number: int, blob: GitObjectId, proposal: BumpProposal | None) -> HistoryStep:
    return HistoryStep(
        commit=GitObjectId(f"{number:040x}"),
        committed_at=datetime(2026, 10, 27, tzinfo=UTC),
        change_line=f"Change {number}",
        items=(ItemStep(ProjectItemKind.PROMPT, ITEM, blob, proposal),),
        whole=proposal,
        confirmation=None,
    )


def test_a_version_keeps_its_first_label_when_the_item_returns_to_it() -> None:
    index = LabelIndex()
    index.apply(_step(1, BLOB_A, None))
    index.apply(_step(2, BLOB_B, REWORDED))
    index.apply(_step(3, BLOB_A, REWORDED))

    assert [str(label.version) for label in index.items[ITEM]] == ["1.0.0", "1.1.0", "1.2.0"]
    assert str(index.by_blob[ITEM, BLOB_A].version) == "1.0.0"
    assert [str(label.version) for label in index.whole] == ["1.0.0", "1.1.0", "1.2.0"]


def test_update_bumps_the_newest_label_and_derive_names_the_runs() -> None:
    choice = workflow_edit_choice(
        SemanticVersion(1, 0, 0),
        SemanticVersion(1, 1, 0),
        VersionBump.MINOR,
        own=True,
        curates=True,
    )
    assert (choice.default, str(choice.current), str(choice.updated)) == (
        WorkflowEdit.UPDATE,
        "1.0.0",
        "1.2.0",
    )


def test_derive_is_the_default_for_a_library_workflow_or_a_major_change() -> None:
    library = workflow_edit_choice(
        SemanticVersion(1, 0, 0),
        SemanticVersion(1, 0, 0),
        VersionBump.MINOR,
        own=False,
        curates=True,
    )
    assert (library.default, library.update_unavailable) == (
        WorkflowEdit.DERIVE,
        UpdateUnavailable.LIBRARY,
    )
    major = workflow_edit_choice(
        SemanticVersion(1, 0, 0),
        SemanticVersion(1, 0, 0),
        VersionBump.MAJOR,
        own=True,
        curates=True,
    )
    assert major.default is WorkflowEdit.DERIVE


def test_only_steps_that_touch_ontology_modules_or_shapes_change_the_data_model() -> None:
    module, shapes = ItemId.generate(), ItemId.generate()

    def step(number: int, *items: ItemStep) -> HistoryStep:
        return HistoryStep(
            commit=GitObjectId(f"{number:040x}"),
            committed_at=datetime(2026, 11, 15, tzinfo=UTC),
            change_line=f"Change {number}",
            items=items,
            whole=REWORDED,
            confirmation=None,
        )

    index = LabelIndex()
    index.apply(step(1, ItemStep(ProjectItemKind.ONTOLOGY_MODULE, module, BLOB_A, None)))
    index.apply(step(2, ItemStep(ProjectItemKind.PROMPT, ITEM, BLOB_A, None)))
    index.apply(step(3, ItemStep(ProjectItemKind.SHAPES, shapes, BLOB_B, None)))
    index.apply(step(4, ItemStep(ProjectItemKind.ONTOLOGY_MODULE, module, None, None)))

    assert index.data_model_commits == {GitObjectId(f"{number:040x}") for number in (1, 3, 4)}, (
        "an added, changed or removed module or shapes changes the data model; a prompt does not"
    )
