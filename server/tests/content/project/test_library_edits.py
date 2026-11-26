"""Which new items of a change set change a library item (ADR-0037 D7): read from what each
commit recorded, never from an item's ancestry. Fictional content only."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from dmw.content.project.item_kinds import ItemLocation, ProjectItemKind, item_path
from dmw.content.project.library_edits import library_edit_trailers, library_edits
from dmw.content.versioning.ports import CommitSummary
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.process.definition_context import BlobReader
    from dmw.content.versioning.ports import RepositoryPath, VersionStore

BASE = GitObjectId("b" * 40)
LIBRARY_STEP = VersionRef(ItemId.generate(), GitObjectId("1" * 40))
LIBRARY_CONTENT = b"kind: step\n# the fictional library step\n"


@dataclass
class _History:
    """A change set's first-parent line on `BASE`: each commit with its message and the item
    files its tree holds."""

    commits: list[tuple[GitObjectId, str, frozenset[RepositoryPath]]] = field(default_factory=list)

    def commit(self, message: str, *items: ItemId | ItemLocation) -> GitObjectId:
        """A commit holding `items`: steps by their IDs, other kinds by their locations."""
        commit = GitObjectId(f"{len(self.commits) + 1:x}".rjust(40, "c"))
        located = [_step(item) if isinstance(item, ItemId) else item for item in items]
        paths = frozenset(item_path(item.kind, item.item_id) for item in located)
        self.commits.append((commit, message, paths))
        return commit

    def _entry(self, commit: GitObjectId) -> int:
        return [entry[0] for entry in self.commits].index(commit)

    def commit_summary(self, commit: GitObjectId) -> CommitSummary | None:
        index = self._entry(commit)
        parent = BASE if index == 0 else self.commits[index - 1][0]
        message = self.commits[index][1]
        return CommitSummary(commit, (parent,), message, None, datetime.now(UTC))

    def merge_base(self, _first: GitObjectId, _second: GitObjectId) -> GitObjectId:
        return BASE  # every commit of the line descends from BASE

    def read_file(self, commit: GitObjectId, path: RepositoryPath) -> object | None:
        held = frozenset() if commit == BASE else self.commits[self._entry(commit)][2]
        return path if path in held else None


def _step(item: ItemId) -> ItemLocation:
    return ItemLocation(ProjectItemKind.STEP, item)


def _pinned_at(commits: set[GitObjectId]) -> Callable[[GitObjectId], BlobReader]:
    """Libraries that hold the library step only at `commits`, as pins a change set adds or
    drops would."""
    return lambda commit: (
        lambda blob: LIBRARY_CONTENT if commit in commits and blob == LIBRARY_STEP.version else None
    )


def _found(
    history: _History, head: GitObjectId, added: list[ItemLocation], pinned: set[GitObjectId]
) -> dict[ItemLocation, bytes]:
    store: VersionStore = history  # type: ignore[assignment]
    found = library_edits(
        store, base=BASE, head=head, added=added, read_library_blob_at=_pinned_at(pinned)
    )
    return {location: edit.content for location, edit in found.items()}


def _edits(
    history: _History, head: GitObjectId, item: ItemId, pinned: set[GitObjectId]
) -> dict[ItemId, bytes]:
    found = _found(history, head, [_step(item)], pinned)
    return {location.item_id: content for location, content in found.items()}


def _derived(copy: ItemId) -> str:
    return f"Edit{library_edit_trailers({copy: LIBRARY_STEP})}"


def test_a_copy_reads_as_its_library_version_after_the_pin_is_dropped() -> None:
    """Spec: D7 and the Sol review of 25 Nov: the version a library edit changes is read where
    its commit found it, so a later commit that drops the library's pin leaves it a change."""
    history = _History()
    copy = ItemId.generate()
    derived = history.commit(_derived(copy), copy)
    head = history.commit("Drop the pin", copy)

    assert _edits(history, head, copy, pinned={derived}) == {copy: LIBRARY_CONTENT}


def test_a_copy_whose_commit_drops_the_pin_reads_as_its_library_version() -> None:
    """Spec: the Sol review of 25 Nov (r2): an edit that drops the library's pin in its own
    commit found the version with the pins it was written on."""
    history = _History()
    copy = ItemId.generate()
    pinned = history.commit("Pin the library")
    head = history.commit(_derived(copy), copy)

    assert _edits(history, head, copy, pinned={pinned}) == {copy: LIBRARY_CONTENT}


def test_an_item_made_again_under_a_copys_id_is_judged_by_its_own_commit() -> None:
    """Spec: the Sol review of 25 Nov: an item removed and made again under the same ID in one
    change set is new unless the commit that made it again recorded a library edit."""
    history = _History()
    item = ItemId.generate()
    derived = history.commit(_derived(item), item)
    history.commit("Remove")
    head = history.commit("Create", item)

    assert _edits(history, head, item, pinned={derived, head}) == {}


def test_an_item_of_another_kind_under_a_copys_id_stays_new() -> None:
    """Spec: the Sol review of 25 Nov (r3): two kinds may share an ID; a competency question a
    later commit makes under a copy's ID is new, and only the copy changes the library step."""
    history = _History()
    copy = ItemId.generate()
    question = ItemLocation(ProjectItemKind.COMPETENCY_QUESTION, copy)
    derived = history.commit(_derived(copy), copy)
    head = history.commit("Ask", copy, question)

    found = _found(history, head, [_step(copy), question], pinned={derived, head})

    assert found == {_step(copy): LIBRARY_CONTENT}
