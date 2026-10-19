"""Three-way merge item by item (D-5). Pure: it sees only the two sides' file changes.

An item is one file. Changed on one side only: that side wins. Changed to the same result
on both sides: nothing to do. Changed differently on both sides: a conflict. Git's
line-level merge is never used, because merging lines inside a document or a Turtle file
can give a result nobody wrote. M2 adds a triple-level merge for Turtle items exactly at
the conflict branch below.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.versioning.ports import PlaceBlob, RemoveFile

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.versioning.ports import FileChange, FileChangeKind, RepositoryPath, TreeChange


@dataclass(frozen=True, slots=True)
class ItemMergeConflict:
    """Both sides changed the item at `path`, to different results."""

    path: RepositoryPath
    target_change: FileChangeKind
    change_set_change: FileChangeKind


@dataclass(frozen=True, slots=True)
class ItemMergeOutcome:
    """What to apply onto the target's head, or why the merge cannot happen."""

    changes_onto_target: tuple[TreeChange, ...]
    conflicts: tuple[ItemMergeConflict, ...]


def merge_item_changes(
    *, target_changes: Sequence[FileChange], change_set_changes: Sequence[FileChange]
) -> ItemMergeOutcome:
    """Merge two sides' changes since their merge base.

    `target_changes` took the merge base to the target's head, `change_set_changes` took it
    to the change set's head. The result applies onto the target's head.
    """
    target_changes_by_path = {change.path: change for change in target_changes}
    changes_onto_target: list[TreeChange] = []
    conflicts: list[ItemMergeConflict] = []
    for change in sorted(change_set_changes, key=lambda change_set_change: change_set_change.path):
        target_change = target_changes_by_path.get(change.path)
        if target_change is None:
            changes_onto_target.append(
                RemoveFile(change.path)
                if change.new_blob is None
                else PlaceBlob(path=change.path, blob=change.new_blob)
            )
        elif target_change.new_blob != change.new_blob:
            conflicts.append(
                ItemMergeConflict(
                    path=change.path,
                    target_change=target_change.kind,
                    change_set_change=change.kind,
                )
            )
    return ItemMergeOutcome(
        changes_onto_target=tuple(changes_onto_target), conflicts=tuple(conflicts)
    )
