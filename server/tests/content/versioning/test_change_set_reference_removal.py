"""Spec (design note of 4 Nov 08:42, steps 5 and A9): erasing a scrapped change set leaves no
ref of it, its branch and its archive alike, and moves no other ref; removing them again
changes nothing."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.versioning.branch_operations import (
    close_change_set_branch_as_scrapped,
    commit_on_branch,
    remove_change_set_references,
    reopen_change_set_branch,
    start_change_set_branch,
)
from dmw.content.versioning.ports import CommitDescription, RepositoryPath, WriteFile
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    branch_reference,
    change_set_archive_reference,
    change_set_branch_reference,
)
from dmw.kernel.ids import ChangeSetId
from tests.content.support import MAIN_BRANCH_NAME, new_collection_id, version_store_provider

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.versioning.ports import ReferenceName, VersionStore

MAIN = branch_reference(MAIN_BRANCH_NAME)
MODULE = RepositoryPath("ontology/fictional-module.ttl")
DESCRIPTION = CommitDescription(message="Fictional change", author=None)


def _commit(store: VersionStore, branch: ReferenceName, content: bytes) -> None:
    commit_on_branch(
        store,
        branch=branch,
        expected_head=store.read_reference(branch),
        changes=[WriteFile(MODULE, content)],
        description=DESCRIPTION,
    )


def test_removing_a_change_sets_refs_takes_its_branch_and_archive_and_nothing_else(
    tmp_path: Path,
) -> None:
    store = version_store_provider(tmp_path).create(new_collection_id())
    _commit(store, MAIN, b"module v1\n")
    erased, kept = ChangeSetId.generate(), ChangeSetId.generate()
    for change_set_id in (erased, kept):
        start_change_set_branch(store, change_set_id=change_set_id, target_branch=MAIN)
        branch = change_set_branch_reference(change_set_id)
        _commit(store, branch, b"module v2\n")
        head = store.read_reference(branch)
        close_change_set_branch_as_scrapped(store, change_set_id=change_set_id, expected_head=head)
    reopen_change_set_branch(store, change_set_id=erased)  # a dangling branch, as A1 leaves one
    before = store.list_references("refs/")

    remove_change_set_references(store, change_set_id=erased)
    remove_change_set_references(store, change_set_id=erased)

    assert {name for name in before if str(erased) in name} == {
        change_set_branch_reference(erased),
        change_set_archive_reference(erased, ChangeSetArchiveOutcome.SCRAPPED),
    }
    assert store.list_references("refs/") == {
        name: target for name, target in before.items() if str(erased) not in name
    }
