"""Helpers for project content tests. All content is fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.versioning.pygit2_store import CommitterIdentity, Pygit2VersionStoreProvider
from dmw.kernel.ids import CollectionId

if TYPE_CHECKING:
    import io
    import threading
    from collections.abc import Iterator, Mapping, Sequence
    from pathlib import Path

    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.versioning.ports import (
        CommitObject,
        CommitSummary,
        FileChange,
        NewCommit,
        ReferenceName,
        ReferenceUpdate,
        RepositoryPath,
        StoredFile,
        TreeEntry,
        VersionStore,
    )
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

MAIN_BRANCH_NAME: Final = "main"
TEST_COMMITTER: Final = CommitterIdentity(name="DMW test", email="dmw-test@dmw.invalid")


def version_store_provider(root_directory: Path) -> Pygit2VersionStoreProvider:
    return Pygit2VersionStoreProvider(
        root_directory=root_directory,
        main_branch_name=MAIN_BRANCH_NAME,
        committer=TEST_COMMITTER,
        synchronise_writes_to_disk=False,
    )


def new_collection_id() -> CollectionId:
    return CollectionId.generate()


class StoreWithBarrierBeforeMerges:
    """Delegates to a real store, but holds every multi-ref update (a merge) at a barrier.

    Racing merges then compute against the same target head before either moves it, so the
    race happens every run instead of by chance.
    """

    def __init__(self, store: VersionStore, barrier: threading.Barrier) -> None:
        self._store = store
        self._barrier = barrier

    def blob_id_of(self, content: bytes) -> GitObjectId:
        return self._store.blob_id_of(content)

    def store_blob_stream(self, stream: io.IOBase, *, size: int) -> GitObjectId:
        return self._store.store_blob_stream(stream, size=size)

    def write_commit(self, new_commit: NewCommit) -> GitObjectId:
        return self._store.write_commit(new_commit)

    def update_references(self, updates: Sequence[ReferenceUpdate]) -> None:
        if len(updates) > 1:
            self._barrier.wait()
        self._store.update_references(updates)

    def read_reference(self, name: ReferenceName) -> GitObjectId | None:
        return self._store.read_reference(name)

    def can_hold_reference(self, name: ReferenceName) -> bool:
        return self._store.can_hold_reference(name)

    def list_references(self, prefix: str) -> dict[ReferenceName, GitObjectId]:
        return self._store.list_references(prefix)

    def read_file(self, commit: GitObjectId, path: RepositoryPath) -> StoredFile | None:
        return self._store.read_file(commit, path)

    def read_blob(self, blob: GitObjectId) -> bytes | None:
        return self._store.read_blob(blob)

    def open_blob_stream(
        self, blob: GitObjectId, *, chunk_size: int = 65_536
    ) -> Iterator[bytes] | None:
        return self._store.open_blob_stream(blob, chunk_size=chunk_size)

    def list_files(self, commit: GitObjectId, directory: RepositoryPath | None) -> list[StoredFile]:
        return self._store.list_files(commit, directory)

    def iter_files(
        self, commit: GitObjectId, directory: RepositoryPath | None
    ) -> Iterator[StoredFile]:
        return self._store.iter_files(commit, directory)

    def iter_tree_entries(self, commit: GitObjectId) -> Iterator[TreeEntry]:
        return self._store.iter_tree_entries(commit)

    def commit_object(self, commit: GitObjectId) -> CommitObject | None:
        return self._store.commit_object(commit)

    def changed_files(
        self, from_commit: GitObjectId | None, to_commit: GitObjectId
    ) -> list[FileChange]:
        return self._store.changed_files(from_commit, to_commit)

    def merge_base(self, first: GitObjectId, second: GitObjectId) -> GitObjectId | None:
        return self._store.merge_base(first, second)

    def commit_summary(self, commit: GitObjectId) -> CommitSummary | None:
        return self._store.commit_summary(commit)

    def first_parent_history(self, start: GitObjectId, limit: int) -> list[CommitSummary]:
        return self._store.first_parent_history(start, limit)


@final
class FixedProjectCurators:
    """`ProjectCurators` with the same curators in every project; none by default."""

    __slots__ = ("_curators",)

    def __init__(self, curators: Mapping[ProjectItemKind, frozenset[UserId]] | None = None) -> None:
        self._curators = dict(curators or {})

    async def curators_by_kind(
        self, project_id: ProjectId
    ) -> Mapping[ProjectItemKind, frozenset[UserId]]:
        del project_id
        return self._curators
