"""The Git version store: fixed versions, atomic compare-and-swap, concurrent writers."""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING

import pytest

from dmw.content.versioning.branch_operations import commit_on_branch
from dmw.content.versioning.ports import (
    CommitDescription,
    FileChangeKind,
    ReferenceName,
    ReferenceUpdate,
    RemoveFile,
    RepositoryPath,
    WriteFile,
)
from dmw.content.versioning.repository_layout import branch_reference
from dmw.kernel.errors import DmwError, ErrorCode
from tests.content.support import MAIN_BRANCH_NAME, new_collection_id, version_store_provider

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.refs import GitObjectId

MAIN = branch_reference(MAIN_BRANCH_NAME)
ALPHA = RepositoryPath("documents/aa/alpha.json")
BETA = RepositoryPath("documents/bb/beta.json")


def _commit(
    store: VersionStore, expected_head: GitObjectId | None, *changes: WriteFile | RemoveFile
) -> GitObjectId:
    return commit_on_branch(
        store,
        branch=MAIN,
        expected_head=expected_head,
        changes=changes,
        description=CommitDescription(message="Fictional change", author=None),
    )


def _file_content(store: VersionStore, commit: GitObjectId, path: RepositoryPath) -> bytes:
    stored_file = store.read_file(commit, path)
    assert stored_file is not None
    content = store.read_blob(stored_file.blob)
    assert content is not None
    return content


def test_old_versions_keep_their_exact_content_after_later_changes(tmp_path: Path) -> None:
    collection_id = new_collection_id()
    store = version_store_provider(tmp_path).create(collection_id)
    first = _commit(store, None, WriteFile(ALPHA, b"alpha one\n"), WriteFile(BETA, b"beta\n"))
    second = _commit(store, first, WriteFile(ALPHA, b"alpha two\n"))
    third = _commit(store, second, RemoveFile(ALPHA))

    assert _file_content(store, first, ALPHA) == b"alpha one\n"
    assert _file_content(store, second, ALPHA) == b"alpha two\n"
    assert store.read_file(third, ALPHA) is None
    assert store.read_file(third, BETA) == store.read_file(first, BETA), "unchanged blob is shared"
    reopened = version_store_provider(tmp_path).open(collection_id)
    assert reopened.read_reference(MAIN) == third


def test_changed_files_lists_only_what_differs(tmp_path: Path) -> None:
    store = version_store_provider(tmp_path).create(new_collection_id())
    first = _commit(store, None, WriteFile(ALPHA, b"alpha\n"))
    second = _commit(store, first, WriteFile(ALPHA, b"alpha changed\n"), WriteFile(BETA, b"b\n"))
    third = _commit(store, second, RemoveFile(ALPHA))

    assert [(change.path, change.kind) for change in store.changed_files(first, second)] == [
        (ALPHA, FileChangeKind.MODIFIED),
        (BETA, FileChangeKind.ADDED),
    ]
    (removal,) = store.changed_files(second, third)
    assert (removal.path, removal.kind, removal.new_blob) == (ALPHA, FileChangeKind.REMOVED, None)
    assert [change.kind for change in store.changed_files(None, first)] == [FileChangeKind.ADDED]


def test_reference_update_with_one_stale_expectation_applies_nothing(tmp_path: Path) -> None:
    store = version_store_provider(tmp_path).create(new_collection_id())
    first = _commit(store, None, WriteFile(ALPHA, b"alpha\n"))
    second = _commit(store, first, WriteFile(BETA, b"beta\n"))
    other = ReferenceName("refs/heads/other")

    with pytest.raises(DmwError) as raised:
        store.update_references(
            [
                ReferenceUpdate(name=other, expected=None, new=first),
                ReferenceUpdate(name=MAIN, expected=first, new=first),  # main is at `second`
            ]
        )

    assert raised.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert store.read_reference(other) is None, "the valid update was not applied either"
    assert store.read_reference(MAIN) == second


def test_concurrent_commits_on_one_head_exactly_one_wins(tmp_path: Path) -> None:
    provider = version_store_provider(tmp_path)
    collection_id = new_collection_id()
    base = _commit(provider.create(collection_id), None, WriteFile(ALPHA, b"base\n"))
    writer_count = 8
    start_together = threading.Barrier(writer_count)
    winners: list[tuple[int, GitObjectId]] = []
    conflicts: list[ErrorCode] = []
    results_lock = threading.Lock()

    def write(writer_number: int) -> None:
        store = provider.open(collection_id)  # each thread opens its own repository handle
        start_together.wait()
        try:
            commit = _commit(store, base, WriteFile(ALPHA, f"writer {writer_number}\n".encode()))
        except DmwError as error:
            with results_lock:
                conflicts.append(error.code)
        else:
            with results_lock:
                winners.append((writer_number, commit))

    threads = [threading.Thread(target=write, args=(number,)) for number in range(writer_count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(winners) == 1
    assert conflicts == [ErrorCode.CONTENT_VERSION_CONFLICT] * (writer_count - 1)
    ((winner_number, winner_commit),) = winners
    store = provider.open(collection_id)
    assert store.read_reference(MAIN) == winner_commit
    assert _file_content(store, winner_commit, ALPHA) == f"writer {winner_number}\n".encode()
