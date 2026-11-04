"""Spec: ADR-0044 judges a merge on the tree it would land (`prospective_merge`), on every
review view and merge admission. Asked again for the same heads, later, it names the same
commit: what was read of that version once is read again from its cache, and no new commit
is written each time. Fictional content."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Self, override

from dmw.content.versioning import pygit2_store
from dmw.content.versioning.branch_operations import (
    commit_on_branch,
    prospective_merge,
    start_change_set_branch,
)
from dmw.content.versioning.ports import CommitDescription, RepositoryPath, WriteFile
from dmw.content.versioning.repository_layout import branch_reference, change_set_branch_reference
from dmw.kernel.ids import ChangeSetId
from tests.content.support import MAIN_BRANCH_NAME, new_collection_id, version_store_provider

if TYPE_CHECKING:
    from datetime import tzinfo
    from pathlib import Path

    import pytest

    from dmw.content.versioning.ports import ReferenceName, VersionStore
    from dmw.kernel.refs import GitObjectId

MAIN = branch_reference(MAIN_BRANCH_NAME)
DESCRIPTION = CommitDescription(message="Fictional change", author=None)


class _Later(datetime):
    """The clock a day on: the second question comes later than the first."""

    @classmethod
    @override
    def now(cls, tz: tzinfo | None = None) -> Self:
        del tz
        return cls(2030, 1, 2, tzinfo=UTC)


def _commit(store: VersionStore, branch: ReferenceName, path: str, text: bytes) -> GitObjectId:
    return commit_on_branch(
        store,
        branch=branch,
        expected_head=store.read_reference(branch),
        changes=(WriteFile(RepositoryPath(path), text),),
        description=DESCRIPTION,
    )


def test_the_same_merge_asked_later_is_the_same_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = version_store_provider(tmp_path).create(new_collection_id())
    _commit(store, MAIN, "labels/fictional-labels.json", b"labels v1\n")
    change_set_id = ChangeSetId.generate()
    start_change_set_branch(store, change_set_id=change_set_id, target_branch=MAIN)
    head = _commit(
        store, change_set_branch_reference(change_set_id), "labels/fictional-labels.json", b"v2\n"
    )
    target = _commit(store, MAIN, "examples/fictional-example.json", b"example\n")

    first = prospective_merge(
        store, target_head=target, change_set_head=head, description=DESCRIPTION
    )
    monkeypatch.setattr(pygit2_store, "datetime", _Later)
    again = prospective_merge(
        store, target_head=target, change_set_head=head, description=DESCRIPTION
    )

    assert not isinstance(first, tuple), "the heads merge without a conflict"
    assert again == first
    summary = store.commit_summary(first)
    assert summary is not None
    assert summary.parents == (target, head)
