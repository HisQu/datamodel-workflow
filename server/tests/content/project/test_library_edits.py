"""Which new items of a change set change a library item (ADR-0037 D7): read from what each
commit recorded, never from an item's ancestry. Fictional content only."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from dmw.content.project.item_kinds import ProjectItemKind, item_path
from dmw.content.project.library_edits import library_edit_trailers, library_edits
from dmw.content.versioning.ports import CommitSummary, FileChange, FileChangeKind
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.process.definition_context import BlobReader
    from dmw.content.versioning.ports import VersionStore

BASE = GitObjectId("b" * 40)
LIBRARY_STEP = VersionRef(ItemId.generate(), GitObjectId("1" * 40))
LIBRARY_CONTENT = b"kind: step\n# the fictional library step\n"


@dataclass
class _History:
    """A change set's first-parent line on `BASE`: each commit with its message and changes."""

    commits: list[tuple[GitObjectId, str, list[FileChange]]] = field(default_factory=list)

    def commit(self, message: str, *changes: FileChange) -> GitObjectId:
        commit = GitObjectId(f"{len(self.commits) + 1:x}".rjust(40, "c"))
        self.commits.append((commit, message, list(changes)))
        return commit

    def parent(self, commit: GitObjectId) -> GitObjectId:
        index = [entry[0] for entry in self.commits].index(commit)
        return BASE if index == 0 else self.commits[index - 1][0]

    def commit_summary(self, commit: GitObjectId) -> CommitSummary | None:
        message = next(entry[1] for entry in self.commits if entry[0] == commit)
        return CommitSummary(commit, (self.parent(commit),), message, None, datetime.now(UTC))

    def merge_base(self, _first: GitObjectId, _second: GitObjectId) -> GitObjectId:
        return BASE  # every commit of the line descends from BASE

    def changed_files(self, _from: GitObjectId | None, to: GitObjectId) -> list[FileChange]:
        return next(entry[2] for entry in self.commits if entry[0] == to)


def _step(item_id: ItemId, kind: FileChangeKind) -> FileChange:
    blob = GitObjectId("2" * 40)
    return FileChange(
        item_path(ProjectItemKind.STEP, item_id),
        kind,
        None if kind is FileChangeKind.ADDED else blob,
        None if kind is FileChangeKind.REMOVED else blob,
    )


def _pinned_at(commits: set[GitObjectId]) -> Callable[[GitObjectId], BlobReader]:
    """Libraries that hold the library step only at `commits`, as pins a change set adds or
    drops would."""
    return lambda commit: (
        lambda blob: LIBRARY_CONTENT if commit in commits and blob == LIBRARY_STEP.version else None
    )


def _edits(history: _History, head: GitObjectId, pinned: set[GitObjectId]) -> dict[ItemId, bytes]:
    store: VersionStore = history  # type: ignore[assignment]
    found = library_edits(store, base=BASE, head=head, read_library_blob_at=_pinned_at(pinned))
    return {item_id: edit.content for item_id, edit in found.items()}


def test_a_copy_reads_as_its_library_version_after_the_pin_is_dropped() -> None:
    """Spec: D7 and the Sol review of 25 Nov: the version a library edit changes is read where
    its commit found it, so a later commit that drops the library's pin leaves it a change."""
    history = _History()
    copy = ItemId.generate()
    derived = history.commit(
        f"Edit{library_edit_trailers({copy: LIBRARY_STEP})}", _step(copy, FileChangeKind.ADDED)
    )
    head = history.commit("Drop the pin")

    assert _edits(history, head, pinned={derived}) == {copy: LIBRARY_CONTENT}


def test_an_item_made_again_under_a_copys_id_is_judged_by_its_own_commit() -> None:
    """Spec: the Sol review of 25 Nov: an item removed and made again under the same ID in one
    change set is new unless the commit that made it again recorded a library edit."""
    history = _History()
    item = ItemId.generate()
    derived = history.commit(
        f"Edit{library_edit_trailers({item: LIBRARY_STEP})}", _step(item, FileChangeKind.ADDED)
    )
    history.commit("Remove", _step(item, FileChangeKind.REMOVED))
    head = history.commit("Create", _step(item, FileChangeKind.ADDED))

    assert _edits(history, head, pinned={derived, head}) == {}
