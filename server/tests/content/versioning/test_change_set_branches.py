"""Change-set branches: all-or-nothing merges, item-level conflicts and racing merges."""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING, cast

import pytest

from dmw.content.versioning.branch_operations import (
    close_change_set_branch_as_scrapped,
    commit_on_branch,
    find_completed_merge,
    merge_change_set_branch,
    reopen_change_set_branch,
    start_change_set_branch,
)
from dmw.content.versioning.ports import (
    CommitDescription,
    ReferenceUpdate,
    RemoveFile,
    RepositoryPath,
    WriteFile,
)
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    branch_reference,
    change_set_archive_reference,
    change_set_branch_reference,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId
from tests.content.support import (
    MAIN_BRANCH_NAME,
    StoreWithBarrierBeforeMerges,
    new_collection_id,
    version_store_provider,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.versioning.ports import ReferenceName, VersionStore
    from dmw.kernel.refs import GitObjectId

MAIN = branch_reference(MAIN_BRANCH_NAME)
LABELS = RepositoryPath("labels/fictional-labels.json")
MODULE = RepositoryPath("ontology/fictional-module.ttl")
EXAMPLE = RepositoryPath("examples/fictional-example.json")
DESCRIPTION = CommitDescription(message="Fictional change", author=None)


def _commit(
    store: VersionStore, branch: ReferenceName, *changes: WriteFile | RemoveFile
) -> GitObjectId:
    return commit_on_branch(
        store,
        branch=branch,
        expected_head=store.read_reference(branch),
        changes=changes,
        description=DESCRIPTION,
    )


def _content(store: VersionStore, commit: GitObjectId, path: RepositoryPath) -> bytes | None:
    stored_file = store.read_file(commit, path)
    return None if stored_file is None else store.read_blob(stored_file.blob)


def _merge(store: VersionStore, change_set_id: ChangeSetId, head: GitObjectId) -> GitObjectId:
    return merge_change_set_branch(
        store,
        change_set_id=change_set_id,
        target_branch=MAIN,
        expected_change_set_head=head,
        expected_target_head=store.read_reference(MAIN),
        description=DESCRIPTION,
    ).merge_commit


def _store_with_main(tmp_path: Path) -> VersionStore:
    store = version_store_provider(tmp_path).create(new_collection_id())
    _commit(store, MAIN, WriteFile(MODULE, b"module v1\n"), WriteFile(LABELS, b"labels v1\n"))
    return store


def test_merge_applies_every_item_of_the_change_set_together(tmp_path: Path) -> None:
    store = _store_with_main(tmp_path)
    change_set_id = ChangeSetId.generate()
    start_change_set_branch(store, change_set_id=change_set_id, target_branch=MAIN)
    branch = change_set_branch_reference(change_set_id)
    _commit(store, branch, WriteFile(MODULE, b"module v2\n"))
    head = _commit(store, branch, WriteFile(LABELS, b"labels v2\n"))
    unrelated = _commit(store, MAIN, WriteFile(EXAMPLE, b"example\n"))  # main moves meanwhile

    merge_commit = _merge(store, change_set_id, head)

    assert store.read_reference(MAIN) == merge_commit
    summary = store.commit_summary(merge_commit)
    assert summary is not None
    assert summary.parents == (unrelated, head)
    assert _content(store, merge_commit, MODULE) == b"module v2\n"
    assert _content(store, merge_commit, LABELS) == b"labels v2\n"
    assert _content(store, merge_commit, EXAMPLE) == b"example\n"
    assert store.read_reference(branch) is None, "a merged change set takes no more commits"
    completed = find_completed_merge(store, change_set_id=change_set_id, target_branch=MAIN)
    assert completed is not None
    assert completed.merge_commit == merge_commit


def test_conflicting_item_stops_the_whole_merge(tmp_path: Path) -> None:
    store = _store_with_main(tmp_path)
    change_set_id = ChangeSetId.generate()
    start_change_set_branch(store, change_set_id=change_set_id, target_branch=MAIN)
    branch = change_set_branch_reference(change_set_id)
    head = _commit(store, branch, WriteFile(MODULE, b"module v2\n"), WriteFile(LABELS, b"l2\n"))
    main_head = _commit(store, MAIN, WriteFile(LABELS, b"labels changed elsewhere\n"))

    with pytest.raises(DmwError) as raised:
        _merge(store, change_set_id, head)

    assert raised.value.code is ErrorCode.CHANGE_SET_MERGE_CONFLICT
    assert raised.value.details["conflicting_items"] == [
        {"path": LABELS.text, "target_change": "modified", "change_set_change": "modified"}
    ]
    assert store.read_reference(MAIN) == main_head, "not even the non-conflicting module merged"
    assert store.read_reference(branch) == head


def test_merge_takes_only_the_reviewed_head(tmp_path: Path) -> None:
    store = _store_with_main(tmp_path)
    change_set_id = ChangeSetId.generate()
    start_change_set_branch(store, change_set_id=change_set_id, target_branch=MAIN)
    branch = change_set_branch_reference(change_set_id)
    reviewed_head = _commit(store, branch, WriteFile(MODULE, b"module v2\n"))
    _commit(store, branch, WriteFile(MODULE, b"module v3, not reviewed\n"))
    main_head = store.read_reference(MAIN)

    with pytest.raises(DmwError) as raised:
        _merge(store, change_set_id, reviewed_head)

    assert raised.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert store.read_reference(MAIN) == main_head


def test_merge_lands_only_on_the_target_head_it_was_checked_against(tmp_path: Path) -> None:
    """Spec: C1-01 item 4 (Sol r2 S5): a merge is checked against the target's head, its pins
    admitted with the bindings there; if the target moved since, nothing merges, even where
    no item conflicts, so nothing unchecked lands."""
    store = _store_with_main(tmp_path)
    change_set_id = ChangeSetId.generate()
    start_change_set_branch(store, change_set_id=change_set_id, target_branch=MAIN)
    head = _commit(store, change_set_branch_reference(change_set_id), WriteFile(EXAMPLE, b"e\n"))
    checked = store.read_reference(MAIN)
    moved = _commit(store, MAIN, WriteFile(LABELS, b"labels v2\n"))

    with pytest.raises(DmwError) as raised:
        merge_change_set_branch(
            store,
            change_set_id=change_set_id,
            target_branch=MAIN,
            expected_change_set_head=head,
            expected_target_head=checked,
            description=DESCRIPTION,
        )

    assert raised.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert store.read_reference(MAIN) == moved


def test_merged_version_never_changes(tmp_path: Path) -> None:
    store = _store_with_main(tmp_path)
    change_set_id = ChangeSetId.generate()
    start_change_set_branch(store, change_set_id=change_set_id, target_branch=MAIN)
    head = _commit(store, change_set_branch_reference(change_set_id), WriteFile(MODULE, b"v2\n"))
    merge_commit = _merge(store, change_set_id, head)

    later = _commit(store, MAIN, WriteFile(MODULE, b"v3\n"), RemoveFile(LABELS))
    with pytest.raises(DmwError) as raised:
        commit_on_branch(
            store,
            branch=change_set_branch_reference(change_set_id),
            expected_head=head,
            changes=[WriteFile(MODULE, b"late edit\n")],
            description=DESCRIPTION,
        )

    assert raised.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert _content(store, merge_commit, MODULE) == b"v2\n"
    assert _content(store, merge_commit, LABELS) == b"labels v1\n"
    history = [summary.commit for summary in store.first_parent_history(later, limit=10)]
    assert history[:2] == [later, merge_commit]


def test_scrapped_change_set_can_be_reopened_with_its_commits(tmp_path: Path) -> None:
    store = _store_with_main(tmp_path)
    change_set_id = ChangeSetId.generate()
    start_change_set_branch(store, change_set_id=change_set_id, target_branch=MAIN)
    branch = change_set_branch_reference(change_set_id)
    head = _commit(store, branch, WriteFile(MODULE, b"v2\n"))

    assert (
        close_change_set_branch_as_scrapped(store, change_set_id=change_set_id, expected_head=head)
        == head
    )
    assert store.read_reference(branch) is None
    assert reopen_change_set_branch(store, change_set_id=change_set_id) == head
    assert store.read_reference(branch) == head


class _ErasedRightAfterTheReopenReadsTheArchive:
    """The store as a reopen sees it while an erasure removes the change set's refs between
    the reopen's read of its archive and its write of the branch (the design note's A3)."""

    def __init__(self, store: VersionStore, change_set_id: ChangeSetId) -> None:
        self._store = store
        self._change_set_id = change_set_id

    def read_reference(self, name: ReferenceName) -> GitObjectId | None:
        read = self._store.read_reference(name)
        archive = change_set_archive_reference(
            self._change_set_id, ChangeSetArchiveOutcome.SCRAPPED
        )
        if name == archive and read is not None:
            self._store.update_references([ReferenceUpdate(name=archive, expected=read, new=None)])
        return read

    def __getattr__(self, name: str) -> object:
        return getattr(self._store, name)


def test_a_reopen_whose_archive_went_after_it_read_it_recreates_no_branch(
    tmp_path: Path,
) -> None:
    """Spec: an erasure and a reopen of one scrapped change set never leave its branch behind;
    the reopen conflicts (design note of 4 Nov, A3)."""
    store = _store_with_main(tmp_path)
    change_set_id = ChangeSetId.generate()
    start_change_set_branch(store, change_set_id=change_set_id, target_branch=MAIN)
    branch = change_set_branch_reference(change_set_id)
    head = _commit(store, branch, WriteFile(MODULE, b"v2\n"))
    close_change_set_branch_as_scrapped(store, change_set_id=change_set_id, expected_head=head)
    racing = cast("VersionStore", _ErasedRightAfterTheReopenReadsTheArchive(store, change_set_id))

    with pytest.raises(DmwError) as raised:
        reopen_change_set_branch(racing, change_set_id=change_set_id)

    assert raised.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert store.read_reference(branch) is None
    assert store.list_references(f"refs/dmw/change-sets/{change_set_id}/") == {}


def test_racing_merges_exactly_one_wins_the_other_retries_and_nothing_is_lost(
    tmp_path: Path,
) -> None:
    provider = version_store_provider(tmp_path)
    collection_id = new_collection_id()
    setup_store = provider.create(collection_id)
    _commit(setup_store, MAIN, WriteFile(MODULE, b"v1\n"), WriteFile(LABELS, b"l1\n"))
    heads: dict[ChangeSetId, GitObjectId] = {}
    for path in (MODULE, LABELS):  # two change sets on different items
        change_set_id = ChangeSetId.generate()
        start_change_set_branch(setup_store, change_set_id=change_set_id, target_branch=MAIN)
        heads[change_set_id] = _commit(
            setup_store, change_set_branch_reference(change_set_id), WriteFile(path, b"v2\n")
        )
    both_computed = threading.Barrier(len(heads))
    outcomes: dict[ChangeSetId, ErrorCode | None] = {}

    def merge(change_set_id: ChangeSetId) -> None:
        store = StoreWithBarrierBeforeMerges(provider.open(collection_id), both_computed)
        try:
            _merge(store, change_set_id, heads[change_set_id])
        except DmwError as error:
            outcomes[change_set_id] = error.code
        else:
            outcomes[change_set_id] = None

    threads = [threading.Thread(target=merge, args=(change_set_id,)) for change_set_id in heads]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(outcomes.values(), key=str) == sorted(
        [None, ErrorCode.CONTENT_VERSION_CONFLICT], key=str
    )
    (loser,) = [change_set_id for change_set_id, code in outcomes.items() if code is not None]
    assert setup_store.read_reference(change_set_branch_reference(loser)) == heads[loser]
    _merge(setup_store, loser, heads[loser])  # the retry merges cleanly onto the winner
    final = setup_store.read_reference(MAIN)
    assert final is not None
    assert _content(setup_store, final, MODULE) == b"v2\n"
    assert _content(setup_store, final, LABELS) == b"v2\n"
