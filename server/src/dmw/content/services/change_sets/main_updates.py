"""Update from main (ADR-0044): merge `main` into a change set's branch, item by item. A
conflict on a maintained item takes `main`'s side, for its rebuild makes it anew; any other
is `CHANGE_SET_MERGE_CONFLICT`. Synchronous; the caller runs it in a worker thread."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.project.item_kinds import item_location_of_path
from dmw.content.services.process.project_libraries import read_bindings
from dmw.content.versioning.branch_operations import update_branch_from_target
from dmw.content.versioning.ports import CommitDescription
from dmw.content.versioning.repository_layout import change_set_branch_reference

if TYPE_CHECKING:
    from dmw.content.versioning.ports import ReferenceName, RepositoryPath, VersionStore
    from dmw.kernel.ids import ChangeSetId, UserId
    from dmw.kernel.refs import GitObjectId


def update_from_main_in_store(
    store: VersionStore,
    *,
    change_set_id: ChangeSetId,
    expected_head: GitObjectId,
    main_branch: ReferenceName,
    actor: UserId,
) -> GitObjectId | None:
    """The change set's new head with what landed on `main`; `None` if there is nothing to
    take. Maintained items are those either side's bindings declare."""
    target = store.read_reference(main_branch)
    if target is None:
        return None
    maintained = {
        item
        for commit in (target, expected_head)
        for found in (read_bindings(store, commit),)
        if found is not None
        for item in found.bindings.maintained_targets()
    }

    def take_main(path: RepositoryPath) -> bool:
        location = item_location_of_path(path)
        return location is not None and location.item_id in maintained

    return update_branch_from_target(
        store,
        branch=change_set_branch_reference(change_set_id),
        expected_head=expected_head,
        target_head=target,
        take_target=take_main,
        description=CommitDescription(message="Update from main", author=actor),
    )
