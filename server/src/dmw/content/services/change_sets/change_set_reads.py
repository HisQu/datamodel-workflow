"""What a change set's commits say between its diff base and its head, read from Git:
pure walks over one store, which `ProjectChangeSetService` runs in a worker thread."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.skills import parse_skill
from dmw.content.project.item_kinds import ProjectItemKind, item_location_of_path
from dmw.content.versioning.blob_reads import required_blob
from dmw.content.versioning.main_history import FirstParentHistory
from dmw.content.versioning.ports import FileChangeKind
from dmw.content.versions.item_changes import change_class
from dmw.kernel.config import ChangeKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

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


def executable_skills_between(
    store: VersionStore, base: GitObjectId, head: GitObjectId
) -> frozenset[ItemLocation]:
    """Skills with any non-Markdown bundle file, at either side of the diff."""
    executable: set[ItemLocation] = set()
    for change in store.changed_files(base, head):
        item = item_location_of_path(change.path)
        if item is None or item.kind is not ProjectItemKind.SKILL:
            continue
        for revision in (base, head):
            stored = store.read_file(revision, change.path)
            if stored is not None:
                skill = parse_skill(required_blob(store, stored.blob)).content
                if any(
                    not file.path.lower().endswith((".md", ".markdown")) for file in skill.files
                ):
                    executable.add(item)
    return frozenset(executable)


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
    try:
        base = required_blob(store, old) if old is not None else None
        head = required_blob(store, new) if new is not None else None
        # Each side's own class too: `change_class` reads an item's kind from its head alone.
        classes = {change_class(kind, base, head, rdf=codec.rdf)} | {
            change_class(kind, None, side, rdf=codec.rdf) for side in (base, head) if side
        }
    except DmwError:
        return False
    return classes <= ROUTINE_CHANGE_KINDS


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
