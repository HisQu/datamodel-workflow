"""What a change set's commits say between its diff base and its head, read from Git:
pure walks over one store, which `ProjectChangeSetService` runs in a worker thread."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.skills import parse_skill
from dmw.content.project.item_kinds import ProjectItemKind, item_location_of_path
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.content.domain.change_sets import ChangeSetRecord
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


def authors_until(
    store: VersionStore,
    record: ChangeSetRecord,
    head: GitObjectId,
    stops: Collection[GitObjectId],
) -> frozenset[UserId]:
    """Who opened the change set or committed to it, walking back from `head` to a commit of
    `stops`. A history too long to walk is refused, not guessed."""
    authors = {record.opened_by}
    for commit in store.first_parent_history(head, _MAXIMUM_AUTHOR_COMMITS):
        if commit.commit in stops:
            return frozenset(authors)
        if commit.author is not None:
            authors.add(commit.author)
    raise DmwError(
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
        "The change set has too many commits to tell who wrote it.",
        details={"change_set_id": str(record.change_set_id), "limit": _MAXIMUM_AUTHOR_COMMITS},
    )
