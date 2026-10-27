"""Which bindings artifact a project has once edits apply (process-governance.md PG-5).

The one owner of that answer. Planning a commit, checking a draft, admitting the
libraries a proposal pins and checking those pins all read it from here:

- `bindings_changes(edits)`: every edit that writes or removes an artifact, and the
  bindings it leaves in that artifact (`None`: removed, or another kind of artifact).
- `bindings_after(stored, edits)`: the bindings of the tree once the edits apply to the
  stored bindings artifact, and the edits that would leave a second one (a project has
  at most one).
- `pins_written(stored, edits)`: the libraries the edits pin anew or at another version
  than the stored bindings do; pinning those is what module A admits (JD-2).
- `pins_dropped(stored, edits)`: the libraries the stored bindings pin and the bindings
  after the edits no longer do; no edit may drop a required one (ADR-0037 D2).

Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import BINDINGS_SCHEMA, project_bindings_of
from dmw.content.project.edit_operations import CreateItem, RemoveItem, ReplaceItem
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.process.bindings import BindingsAt, ProjectBindings
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.kernel.ids import ItemId, ProjectId

SECOND_BINDINGS: Final = (
    f"A project has at most one {BINDINGS_SCHEMA} artifact; remove or replace the other one "
    "in the same commit."
)


@dataclass(frozen=True, slots=True)
class BindingsChange:
    """One edit of an artifact, as far as the project's bindings go."""

    edit_index: int
    item_id: ItemId | None
    """The artifact it writes or removes; `None` for one created with a new ID."""
    bindings: ProjectBindings | None
    """The bindings the artifact holds afterwards; `None` if removed or another artifact."""


@dataclass(frozen=True, slots=True)
class BindingsAfter:
    bindings: ProjectBindings | None
    """The project's bindings once the changes apply; `None` for a project without."""
    second: tuple[int, ...]
    """The edits that would leave a second bindings artifact; empty if there is one or none."""


def bindings_changes(edits: Sequence[ItemEdit]) -> tuple[BindingsChange, ...]:
    """Every edit that writes or removes an artifact, in order."""
    changes: list[BindingsChange] = []
    for index, edit in enumerate(edits):
        match edit:
            case CreateItem(content=ArtifactContent() as artifact, item_id=item_id):
                changes.append(BindingsChange(index, item_id, project_bindings_of(artifact)))
            case ReplaceItem(content=ArtifactContent() as artifact, item_id=item_id):
                changes.append(BindingsChange(index, item_id, project_bindings_of(artifact)))
            case RemoveItem(kind=ProjectItemKind.ARTIFACT, item_id=item_id):
                changes.append(BindingsChange(index, item_id, None))
            case _:
                pass
    return tuple(changes)


def bindings_after(stored: BindingsAt | None, edits: Sequence[ItemEdit]) -> BindingsAfter:
    """The bindings of the tree once `edits` apply to the `stored` bindings artifact."""
    held: dict[ItemId | int, tuple[int | None, ProjectBindings]] = {}
    if stored is not None:
        held[stored.reference.item_id] = (None, stored.bindings)
    for change in bindings_changes(edits):
        key: ItemId | int = change.item_id if change.item_id is not None else change.edit_index
        if change.bindings is None:
            held.pop(key, None)
        else:
            held[key] = (change.edit_index, change.bindings)
    if len(held) <= 1:
        return BindingsAfter(next((bindings for _, bindings in held.values()), None), ())
    second = tuple(index for index, _ in held.values() if index is not None)
    return BindingsAfter(None, second)


def pins_dropped(stored: BindingsAt | None, edits: Sequence[ItemEdit]) -> frozenset[ProjectId]:
    """The libraries `stored` pins that the bindings once `edits` apply do not; all of them
    if the edits remove the bindings artifact."""
    if stored is None:
        return frozenset()
    after = bindings_after(stored, edits).bindings
    kept = frozenset() if after is None else frozenset(after.library_versions)
    return frozenset(stored.bindings.library_versions) - kept


def pins_written(stored: ProjectBindings | None, edits: Sequence[ItemEdit]) -> frozenset[ProjectId]:
    """The libraries any bindings the edits write pin anew, or at another version than
    `stored` does. A pin the edits keep as it is is not pinned again (JD-2)."""
    kept = {} if stored is None else stored.library_versions
    return frozenset(
        library
        for change in bindings_changes(edits)
        if change.bindings is not None
        for library, version in change.bindings.library_versions.items()
        if kept.get(library) != version
    )
