"""Where repositories live on disk and how their refs are named (D-1, D-5).

<root>/<collection id>.git          one per corpus, and one per project's content

The path is short on purpose: libgit2 on Windows fails on paths over 260 characters, and a
repository's own lock files add about 70 to it.

refs/heads/<main branch>                          merged versions
refs/heads/change-sets/<change set id>            an open (or sent back) change set
refs/dmw/change-sets/<change set id>/merged       its head when merged; never moved
refs/dmw/change-sets/<change set id>/scrapped     its head when last scrapped
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.versioning.ports import ReferenceName

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.ids import ChangeSetId, CollectionId

REPOSITORY_DIRECTORY_SUFFIX: Final = ".git"


class ChangeSetArchiveOutcome(StrEnum):
    """Why a change set's branch was closed; names its archive ref."""

    MERGED = "merged"
    SCRAPPED = "scrapped"


def repository_directory(root_directory: Path, collection_id: CollectionId) -> Path:
    return root_directory / f"{collection_id}{REPOSITORY_DIRECTORY_SUFFIX}"


def branch_reference(branch_name: str) -> ReferenceName:
    return ReferenceName(f"refs/heads/{branch_name}")


def change_set_branch_reference(change_set_id: ChangeSetId) -> ReferenceName:
    return ReferenceName(f"refs/heads/change-sets/{change_set_id}")


def change_set_archive_reference(
    change_set_id: ChangeSetId, outcome: ChangeSetArchiveOutcome
) -> ReferenceName:
    return ReferenceName(f"refs/dmw/change-sets/{change_set_id}/{outcome.value}")
