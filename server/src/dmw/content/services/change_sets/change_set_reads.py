"""What a change set's commits say between its diff base and its head, read from Git:
pure walks over one store, which `ProjectChangeSetService` runs in a worker thread."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.domain.collections import CollectionKind
from dmw.content.project.item_kinds import ProjectItemKind, item_location_of_path
from dmw.content.versioning.blob_reads import required_blob
from dmw.content.versioning.main_history import FirstParentHistory
from dmw.content.versioning.ports import FileChangeKind
from dmw.content.versions.item_changes import change_class, highest_change_class
from dmw.kernel.config import ChangeKind
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.versioning.ports import ReferenceName, VersionStore
    from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

_MAXIMUM_AUTHOR_COMMITS: Final = 100_000
"""Commits walked to find a change set's authors; more is refused, never guessed."""
_OF_KIND: Final = {
    CollectionKind.PROJECT_CONTENT: " of a project's content",
    CollectionKind.CORPUS: " of a corpus",
}


def no_change_set(change_set_id: ChangeSetId, of_kind: str = "") -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        f"No change set{of_kind} has this ID.",
        details={"resource_kind": "change_set", "change_set_id": str(change_set_id)},
    )


def held_collection(
    collection: CollectionRecord | None,
    change_set_id: ChangeSetId,
    kind: CollectionKind,
    asked_for: ProjectId | None,
) -> CollectionRecord:
    """The change set's collection, if it is of `kind` and of the project `asked_for`. Asked
    for a project, every other one is refused as an ID nothing has; without one, the refusal
    names the kind."""
    if (
        collection is None
        or collection.kind is not kind
        or (asked_for is not None and collection.project_id != asked_for)
    ):
        raise no_change_set(change_set_id, _OF_KIND[kind] if asked_for is None else "")
    return collection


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
    return _classes_between(store, base, head, codec, with_removed=True)


def own_work_between(
    store: VersionStore, base: GitObjectId, head: GitObjectId, codec: ItemFileCodec
) -> dict[ItemLocation, ChangeKind]:
    """The touched items an author may cover as their own work, each with its class of change,
    whose row of the merge rules decides it (ADR-0028 amendment of 14 Dec; Johannes, 14 Dec
    13:20: "we do not want the extra approve step"): every touched item but one with a removed
    file, which is never own work."""
    return _classes_between(store, base, head, codec, with_removed=False)


def _classes_between(
    store: VersionStore,
    base: GitObjectId,
    head: GitObjectId,
    codec: ItemFileCodec,
    *,
    with_removed: bool,
) -> dict[ItemLocation, ChangeKind]:
    classes: dict[ItemLocation, ChangeKind] = {}
    removed: set[ItemLocation] = set()
    for change in store.changed_files(base, head):
        item = item_location_of_path(change.path)
        if item is None:
            continue
        if change.kind is FileChangeKind.REMOVED:
            removed.add(item)
        found = _item_class(store, item.kind, change.old_blob, change.new_blob, codec)
        known = classes.get(item)
        classes[item] = found if known is None else highest_change_class(known, found)
    if with_removed:
        return classes
    return {item: kind for item, kind in classes.items() if item not in removed}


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
        return change_class(kind, base, head, rdf=codec.rdf)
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
