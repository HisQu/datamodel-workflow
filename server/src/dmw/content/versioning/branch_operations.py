"""Branch operations of project content, each ending in one atomic ref update (D-5).

Every function writes its objects first (invisible) and then makes them visible with a
single `update_references` call that names the value each ref must still hold. So each
operation happens completely or not at all, and of two concurrent writers expecting the
same value exactly one wins. Synchronous; callers run them in a worker thread.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from dmw.content.versioning.item_merge import merge_item_changes
from dmw.content.versioning.ports import (
    CommitDescription,
    NewCommit,
    PlaceBlob,
    ReferenceUpdate,
    RemoveFile,
)
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    change_set_archive_prefix,
    change_set_archive_reference,
    change_set_branch_reference,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from pydantic import JsonValue

    from dmw.content.versioning.ports import (
        ReferenceName,
        RepositoryPath,
        TreeChange,
        VersionStore,
    )
    from dmw.kernel.ids import ChangeSetId
    from dmw.kernel.refs import GitObjectId

CHANGE_SET_TRAILER: Final = "DMW-Change-Set"
PROSPECTIVE_MERGE_TIME: Final = datetime(1970, 1, 1, tzinfo=UTC)
"""The time a prospective merge says it was made. It is named by no ref and never shown, so
a fixed time makes it one commit for one pair of heads, however often it is asked."""
HISTORY_SEARCH_LIMIT: Final = 10_000
"""How far back along a branch a lagging record looks for a commit it did not keep: a
change set's merge commit on `main`, or its first commit on its own branch."""


@dataclass(frozen=True, slots=True)
class ChangeSetMerge:
    """A completed merge: the change-set head that was merged and the merge commit."""

    change_set_head: GitObjectId
    merge_commit: GitObjectId


def commit_on_branch(
    store: VersionStore,
    *,
    branch: ReferenceName,
    expected_head: GitObjectId | None,
    changes: Sequence[TreeChange],
    description: CommitDescription,
) -> GitObjectId:
    """Commit `changes` on top of `expected_head` and move `branch` there, or conflict.

    `expected_head` `None` creates the branch with a first commit.
    """
    parents = (expected_head,) if expected_head is not None else ()
    commit = store.write_commit(
        NewCommit(
            parents=parents,
            tree_base=expected_head,
            changes=tuple(changes),
            description=description,
        )
    )
    store.update_references([ReferenceUpdate(name=branch, expected=expected_head, new=commit)])
    return commit


def start_change_set_branch(
    store: VersionStore, *, change_set_id: ChangeSetId, target_branch: ReferenceName
) -> GitObjectId:
    """Create the change set's branch at the target's head; return that base commit."""
    base_commit = _required_head(store, target_branch)
    store.update_references(
        [
            ReferenceUpdate(
                name=change_set_branch_reference(change_set_id), expected=None, new=base_commit
            )
        ]
    )
    return base_commit


def update_branch_from_target(  # noqa: PLR0913 - one update and the heads it was asked at
    store: VersionStore,
    *,
    branch: ReferenceName,
    expected_head: GitObjectId,
    target_head: GitObjectId,
    take_target: Callable[[RepositoryPath], bool],
    description: CommitDescription,
) -> GitObjectId | None:
    """Merge the target's head into a change set's branch, item by item, as a merge would
    the other way (ADR-0044, "Update from main"): a commit with both heads as parents on top
    of `expected_head`; `None` if the branch holds the target's head already. A conflict on
    a path `take_target` admits takes the target's side; any other refuses with
    `CHANGE_SET_MERGE_CONFLICT`, listing the items, and changes nothing."""
    merge_base = store.merge_base(target_head, expected_head)
    if merge_base == target_head:
        return None
    target_changes = store.changed_files(merge_base, target_head)
    outcome = merge_item_changes(
        target_changes=store.changed_files(merge_base, expected_head),
        change_set_changes=target_changes,
    )
    target_by_path = {change.path: change for change in target_changes}
    taken: list[TreeChange] = []
    refused: list[JsonValue] = []
    for conflict in outcome.conflicts:
        if take_target(conflict.path):
            blob = target_by_path[conflict.path].new_blob
            taken.append(
                RemoveFile(conflict.path)
                if blob is None
                else PlaceBlob(path=conflict.path, blob=blob)
            )
        else:
            refused.append({"path": conflict.path.text})
    if refused:
        raise DmwError(
            ErrorCode.CHANGE_SET_MERGE_CONFLICT,
            f"{len(refused)} item(s) were changed both in the change set and in the target "
            "since the change set started; nothing was updated.",
            details={"conflicting_items": refused},
        )
    commit = store.write_commit(
        NewCommit(
            parents=(expected_head, target_head),
            tree_base=expected_head,
            changes=(*outcome.changes_onto_target, *taken),
            description=description,
        )
    )
    store.update_references([ReferenceUpdate(name=branch, expected=expected_head, new=commit)])
    return commit


def prospective_merge(
    store: VersionStore,
    *,
    target_head: GitObjectId,
    change_set_head: GitObjectId,
    description: CommitDescription,
) -> GitObjectId | tuple[RepositoryPath, ...]:
    """The commit merging `change_set_head` onto `target_head` would make, written but named
    by no ref, so its tree can be read before the merge (ADR-0044's check of what lands); the
    paths both sides changed if the merge would conflict. Its tree is the merge's own: the
    same item merge. The same heads give the same commit (`PROSPECTIVE_MERGE_TIME`), so a
    version read once is read again from cache."""
    merge_base = store.merge_base(target_head, change_set_head)
    outcome = merge_item_changes(
        target_changes=store.changed_files(merge_base, target_head),
        change_set_changes=store.changed_files(merge_base, change_set_head),
    )
    if outcome.conflicts:
        return tuple(conflict.path for conflict in outcome.conflicts)
    return store.write_commit(
        NewCommit(
            parents=(target_head, change_set_head),
            tree_base=target_head,
            changes=outcome.changes_onto_target,
            description=description,
            committed_at=PROSPECTIVE_MERGE_TIME,
        )
    )


def prospective_commit(
    store: VersionStore,
    *,
    parent: GitObjectId,
    changes: Sequence[TreeChange],
    description: CommitDescription,
) -> GitObjectId:
    """The commit `changes` on `parent` would make, written but named by no ref, so what it
    would change can be read before anyone proposes it (an import's dry run, #289). The same
    changes give the same commit, as `prospective_merge`'s do."""
    return store.write_commit(
        NewCommit(
            parents=(parent,),
            tree_base=parent,
            changes=tuple(changes),
            description=description,
            committed_at=PROSPECTIVE_MERGE_TIME,
        )
    )


def merge_change_set_branch(  # noqa: PLR0913 - one merge and the heads it was checked at
    store: VersionStore,
    *,
    change_set_id: ChangeSetId,
    target_branch: ReferenceName,
    expected_change_set_head: GitObjectId,
    expected_target_head: GitObjectId | None,
    description: CommitDescription,
) -> ChangeSetMerge:
    """Merge the change set into the target, all items or none.

    `expected_change_set_head` is the head the reviewer saw, and `expected_target_head` the
    target's head the merge was checked against: anything else is a conflict, so nothing
    unreviewed is merged and nothing unchecked lands. In one ref transaction the target moves
    from that head to the merge commit, the change-set branch is deleted (later commits to it
    fail) and the archive ref `merged` records the merged head.
    """
    change_set_branch = change_set_branch_reference(change_set_id)
    change_set_head = store.read_reference(change_set_branch)
    if change_set_head != expected_change_set_head:
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "The change set has changed since it was reviewed; nothing was merged.",
            details={
                "change_set_id": str(change_set_id),
                "expected_head": str(expected_change_set_head),
                "current_head": str(change_set_head) if change_set_head is not None else None,
            },
        )
    target_head = _required_head(store, target_branch)
    if target_head != expected_target_head:
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "The target has changed since the merge was checked; nothing was merged.",
            details={"change_set_id": str(change_set_id), "current_head": str(target_head)},
        )
    merge_base = store.merge_base(target_head, expected_change_set_head)
    outcome = merge_item_changes(
        target_changes=store.changed_files(merge_base, target_head),
        change_set_changes=store.changed_files(merge_base, expected_change_set_head),
    )
    if outcome.conflicts:
        conflicting_items: list[JsonValue] = [
            {
                "path": conflict.path.text,
                "target_change": conflict.target_change.value,
                "change_set_change": conflict.change_set_change.value,
            }
            for conflict in outcome.conflicts
        ]
        raise DmwError(
            ErrorCode.CHANGE_SET_MERGE_CONFLICT,
            f"{len(outcome.conflicts)} item(s) were changed both in the change set and in the "
            "target since the change set started; nothing was merged.",
            details={"change_set_id": str(change_set_id), "conflicting_items": conflicting_items},
        )
    merge_commit = store.write_commit(
        NewCommit(
            parents=(target_head, expected_change_set_head),
            tree_base=target_head,
            changes=outcome.changes_onto_target,
            description=CommitDescription(
                message=f"{description.message}\n\n{CHANGE_SET_TRAILER}: {change_set_id}\n",
                author=description.author,
            ),
        )
    )
    store.update_references(
        [
            ReferenceUpdate(name=target_branch, expected=target_head, new=merge_commit),
            ReferenceUpdate(name=change_set_branch, expected=expected_change_set_head, new=None),
            ReferenceUpdate(
                name=change_set_archive_reference(change_set_id, ChangeSetArchiveOutcome.MERGED),
                expected=None,
                new=expected_change_set_head,
            ),
        ]
    )
    return ChangeSetMerge(change_set_head=expected_change_set_head, merge_commit=merge_commit)


def find_completed_merge(
    store: VersionStore, *, change_set_id: ChangeSetId, target_branch: ReferenceName
) -> ChangeSetMerge | None:
    """The merge of this change set if Git has one, for a record that lags behind Git."""
    merged_head = store.read_reference(
        change_set_archive_reference(change_set_id, ChangeSetArchiveOutcome.MERGED)
    )
    if merged_head is None:
        return None
    for summary in store.first_parent_history(
        _required_head(store, target_branch), HISTORY_SEARCH_LIMIT
    ):
        if summary.parents[1:2] == (merged_head,):
            return ChangeSetMerge(change_set_head=merged_head, merge_commit=summary.commit)
    raise DmwError(
        ErrorCode.CONTENT_STORE_FAILED,
        "The change set is archived as merged, but no merge commit was found.",
        details={"change_set_id": str(change_set_id), "merged_head": str(merged_head)},
    )


def first_commit_after(store: VersionStore, *, base: GitObjectId, head: GitObjectId) -> GitObjectId:
    """The commit on `head`'s first-parent line whose parent is `base`: a change set's first
    write, whoever committed after it. `base` itself if nothing was committed on it."""
    if head == base:
        return base
    for summary in store.first_parent_history(head, HISTORY_SEARCH_LIMIT):
        if summary.parents[:1] == (base,):
            return summary.commit
    raise DmwError(
        ErrorCode.CONTENT_STORE_FAILED,
        "No commit on the change set's branch follows its base.",
        details={"base": str(base), "head": str(head)},
    )


def close_change_set_branch_as_scrapped(
    store: VersionStore, *, change_set_id: ChangeSetId, expected_head: GitObjectId | None
) -> GitObjectId:
    """Delete the branch and keep its head under the `scrapped` archive ref; return it.
    With `expected_head`, only while the branch is still there: a commit since conflicts."""
    change_set_branch = change_set_branch_reference(change_set_id)
    archive = change_set_archive_reference(change_set_id, ChangeSetArchiveOutcome.SCRAPPED)
    head = expected_head or _required_head(store, change_set_branch)
    store.update_references(
        [
            ReferenceUpdate(name=change_set_branch, expected=head, new=None),
            ReferenceUpdate(name=archive, expected=store.read_reference(archive), new=head),
        ]
    )
    return head


def confirm_change_set_head(
    store: VersionStore, *, change_set_id: ChangeSetId, head: GitObjectId
) -> None:
    """`CONTENT_VERSION_CONFLICT` unless the branch is at `head`, checked under the branch's
    lock as a commit is, so a decision on `head` is ordered against commits. Moves nothing."""
    branch = change_set_branch_reference(change_set_id)
    store.update_references([ReferenceUpdate(name=branch, expected=head, new=head)])


def reopen_change_set_branch(store: VersionStore, *, change_set_id: ChangeSetId) -> GitObjectId:
    """Recreate a scrapped change set's branch at its archived head; return it. The archive is
    locked and expected at that head in the same update, so a reopen and the change set's
    erasure (`remove_change_set_references`) never leave a branch behind."""
    archive = change_set_archive_reference(change_set_id, ChangeSetArchiveOutcome.SCRAPPED)
    head = _required_head(store, archive)
    store.update_references(
        [
            ReferenceUpdate(
                name=change_set_branch_reference(change_set_id), expected=None, new=head
            ),
            ReferenceUpdate(name=archive, expected=head, new=head),
        ]
    )
    return head


_REMOVAL_ATTEMPTS: Final = 3
"""Reads and removals of a change set's refs before a writer that keeps moving one wins."""


def remove_change_set_references(store: VersionStore, *, change_set_id: ChangeSetId) -> None:
    """Remove every ref of the change set, its branch and its archives, in one update that
    expects each at the value just read; a ref that moved meanwhile is read again. An absent
    branch is locked as absent, so a reopen that creates it meanwhile conflicts (Sol r1 S1).
    Removing refs that are gone changes nothing. Only for a change set being erased."""
    branch = change_set_branch_reference(change_set_id)
    for attempt in range(1, _REMOVAL_ATTEMPTS + 1):
        found: dict[ReferenceName, GitObjectId | None] = dict(
            store.list_references(change_set_archive_prefix(change_set_id))
        )
        found[branch] = store.read_reference(branch)
        if all(target is None for target in found.values()):
            return  # no archive either: no reopen can create the branch
        try:
            store.update_references(
                [
                    ReferenceUpdate(name=name, expected=target, new=None)
                    for name, target in found.items()
                ]
            )
        except DmwError as error:
            if error.code is not ErrorCode.CONTENT_VERSION_CONFLICT or attempt == _REMOVAL_ATTEMPTS:
                raise
        else:
            return


def _required_head(store: VersionStore, branch: ReferenceName) -> GitObjectId:
    head = store.read_reference(branch)
    if head is None:
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            f"The reference '{branch}' does not exist (any more).",
            details={"reference_name": str(branch)},
        )
    return head
