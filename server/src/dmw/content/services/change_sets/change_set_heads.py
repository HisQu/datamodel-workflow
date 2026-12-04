"""A project change set's heads in Git: the head it shows (its branch or the archive ref it
was closed under), the base it is compared with, and the items it touches."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.project.item_kinds import item_location_of_path
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    change_set_archive_reference,
    change_set_branch_reference,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.versioning.ports import ReferenceName, VersionStore
    from dmw.kernel.ids import ChangeSetId, CollectionId
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class ComparedVersions:
    """A change set's displayed head and the base its diff and checks compare it with."""

    collection_id: CollectionId
    base: GitObjectId
    head: GitObjectId


def touched_items(
    store: VersionStore, base: GitObjectId, head: GitObjectId
) -> tuple[ItemLocation, ...]:
    locations = (item_location_of_path(change.path) for change in store.changed_files(base, head))
    return tuple(location for location in locations if location is not None)


def displayed_head_of(store: VersionStore, record: ChangeSetRecord) -> GitObjectId:
    """The head a change set shows: its branch, or the archive ref it was closed under."""
    branch = change_set_branch_reference(record.change_set_id)
    merged = change_set_archive_reference(record.change_set_id, ChangeSetArchiveOutcome.MERGED)
    scrapped = change_set_archive_reference(record.change_set_id, ChangeSetArchiveOutcome.SCRAPPED)
    candidates: tuple[ReferenceName, ...] = {
        ChangeSetState.MERGED: (merged, branch),
        ChangeSetState.SCRAPPED: (scrapped, branch, merged),
    }.get(record.state, (branch, merged, scrapped))
    for reference in candidates:
        head = store.read_reference(reference)
        if head is not None:
            return head
    raise DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        "The change set has neither a branch nor an archive ref.",
        details={"change_set_id": str(record.change_set_id)},
    )


def branch_closed_as_scrapped(store: VersionStore, change_set_id: ChangeSetId) -> bool:
    """True if the branch is gone and its head is archived as scrapped."""
    branch_head = store.read_reference(change_set_branch_reference(change_set_id))
    archived_head = store.read_reference(
        change_set_archive_reference(change_set_id, ChangeSetArchiveOutcome.SCRAPPED)
    )
    return branch_head is None and archived_head is not None
