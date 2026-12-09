"""What a change set's commits say between its diff base and its head, read from Git:
pure walks over one store, which `ProjectChangeSetService` runs in a worker thread."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.project.item_kinds import ProjectItemKind, item_location_of_path
from dmw.content.versioning.blob_reads import required_blob
from dmw.content.versioning.main_history import FirstParentHistory
from dmw.content.versioning.ports import FileChangeKind
from dmw.content.versions.item_changes import highest_change_class, item_change_class
from dmw.kernel.config import ChangeKind
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.versioning.ports import ReferenceName, VersionStore
    from dmw.kernel.ids import UserId
    from dmw.kernel.refs import GitObjectId

_MAXIMUM_AUTHOR_COMMITS: Final = 100_000
"""Commits walked to find a change set's authors; more is refused, never guessed."""


def diff_base(
    store: VersionStore, record: ChangeSetRecord, head: GitObjectId, main_branch: ReferenceName
) -> GitObjectId:
    """The merge base with the target: with `main_branch` while unmerged, with the merge
    commit's first parent once merged."""
    if record.merge is not None:
        merge_commit = store.commit_summary(record.merge.merge_commit)
        target = merge_commit.parents[0] if merge_commit is not None else record.base_commit
    else:
        target = store.read_reference(main_branch) or record.base_commit
    return store.merge_base(target, head) or record.base_commit


def change_classes_between(
    store: VersionStore, base: GitObjectId, head: GitObjectId, codec: ItemFileCodec
) -> dict[ItemLocation, ChangeKind]:
    """Each touched item's class of change (ADR-0028-D2), the highest of its changed files;
    a file that does not parse as the item's definition is classed as governance, as
    anything not recognised is."""
    classes: dict[ItemLocation, ChangeKind] = {}
    for change in store.changed_files(base, head):
        item = item_location_of_path(change.path)
        if item is None:
            continue
        found = _item_class(store, item.kind, change.old_blob, change.new_blob, codec)
        known = classes.get(item)
        classes[item] = found if known is None else highest_change_class(known, found)
    return classes


ROUTINE_CHANGE_KINDS: Final = frozenset({ChangeKind.EDITORIAL, ChangeKind.PROCESS})
"""The classes of routine process work (ADR-0028-D2) an author may cover themselves where
the project's rules let them (F-A, 25 Nov)."""

ROUTINE_ITEM_KINDS: Final = frozenset(
    {ProjectItemKind.WORKFLOW, ProjectItemKind.STEP, ProjectItemKind.ARTIFACT}
)
"""Johannes, 25 Nov (F-A): "their own plain Workflow, step or artifact". Skills, tools,
prompts, label lists and the rest keep their curators."""


def routine_changes_between(
    store: VersionStore, base: GitObjectId, head: GitObjectId, codec: ItemFileCodec
) -> frozenset[ItemLocation]:
    """The touched Workflows, steps and artifacts whose every changed file is routine process
    work: an editorial or process change (ADR-0028-D2) between sides that are each of a routine
    class, so an artifact that was or becomes a bindings item is not. A removed item, a file
    that does not parse as the item's definition and any other class leave the item out: what
    is not recognised is never routine."""
    routine: set[ItemLocation] = set()
    excluded: set[ItemLocation] = set()
    for change in store.changed_files(base, head):
        item = item_location_of_path(change.path)
        if item is None or item.kind not in ROUTINE_ITEM_KINDS or item in excluded:
            continue
        if change.kind is not FileChangeKind.REMOVED and _is_routine(
            store, item.kind, change.old_blob, change.new_blob, codec
        ):
            routine.add(item)
        else:
            excluded.add(item)
            routine.discard(item)
    return frozenset(routine)


def _is_routine(
    store: VersionStore,
    kind: ProjectItemKind,
    old: GitObjectId | None,
    new: GitObjectId | None,
    codec: ItemFileCodec,
) -> bool:
    return _item_class(store, kind, old, new, codec) in ROUTINE_CHANGE_KINDS


def _item_class(
    store: VersionStore,
    kind: ProjectItemKind,
    old: GitObjectId | None,
    new: GitObjectId | None,
    codec: ItemFileCodec,
) -> ChangeKind:
    try:
        base = required_blob(store, old) if old is not None else None
        head = required_blob(store, new) if new is not None else None
        return item_change_class(kind, base, head, rdf=codec.rdf)
    except DmwError:
        return ChangeKind.GOVERNANCE


def authors_until(
    store: VersionStore,
    record: ChangeSetRecord,
    head: GitObjectId,
    stops: Collection[GitObjectId],
) -> frozenset[UserId]:
    """Who opened the change set or committed to it, walking back from `head` to a commit of
    `stops`. A history too long to walk is refused, not guessed."""
    authors = FirstParentHistory(store, head, _MAXIMUM_AUTHOR_COMMITS).authors_until(stops)
    if authors is not None:
        return authors | {record.opened_by}
    raise DmwError(
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
        "The change set has too many commits to tell who wrote it.",
        details={"change_set_id": str(record.change_set_id), "limit": _MAXIMUM_AUTHOR_COMMITS},
    )
