"""The pygit2 (libgit2) adapter of the version store port.

The only module of project content that imports pygit2. Repositories are bare: DMW writes
objects directly and never checks files out.
"""

from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final, final

import pygit2
from pygit2.enums import DeltaStatus, FileMode, SortMode

from dmw.content.versioning.blob_pack import write_blob_packs
from dmw.content.versioning.ports import (
    CommitObject,
    CommitSummary,
    FileChange,
    FileChangeKind,
    PlaceBlob,
    ReferenceName,
    RemoveFile,
    RepositoryPath,
    StoredFile,
    TreeEntry,
    WriteFile,
    WriteSourceFile,
)
from dmw.content.versioning.repository_layout import branch_reference, repository_directory
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping, Sequence

    from dmw.content.versioning.ports import (
        NewCommit,
        ReferenceObserver,
        ReferenceUpdate,
        TreeChange,
    )
    from dmw.kernel.ids import CollectionId

_REFERENCE_LOG_MESSAGE: Final = "dmw: update"
PACKED_WRITE_MINIMUM: Final = 512
"""From this many new files on, a commit writes its blobs as packs, not loose objects."""
_DELTA_KINDS: Final[Mapping[DeltaStatus, FileChangeKind]] = {
    DeltaStatus.ADDED: FileChangeKind.ADDED,
    DeltaStatus.MODIFIED: FileChangeKind.MODIFIED,
    DeltaStatus.DELETED: FileChangeKind.REMOVED,
}

type _PathSegments = tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CommitterIdentity:
    """Who commits: the server. Authors are users, written by ID only."""

    name: str
    email: str


@final
class Pygit2VersionStoreProvider:
    __slots__ = (
        "_committer",
        "_durable",
        "_main_branch_name",
        "_observer_factory",
        "_root_directory",
    )

    def __init__(
        self,
        *,
        root_directory: Path,
        main_branch_name: str,
        committer: CommitterIdentity,
        synchronise_writes_to_disk: bool,
        observer_factory: Callable[[CollectionId, Path], ReferenceObserver] | None = None,
    ) -> None:
        """`observer_factory` gives each repository the observer its stores tell about ref
        moves (the host's event log)."""
        self._observer_factory = observer_factory
        self._durable = synchronise_writes_to_disk
        self._root_directory = root_directory
        self._main_branch_name = main_branch_name
        self._committer = committer
        # A libgit2 process-wide option: fsync objects and refs before a write returns.
        pygit2.settings.enable_fsync_gitdir(synchronise_writes_to_disk)

    def create(self, collection_id: CollectionId) -> Pygit2VersionStore:
        directory = repository_directory(self._root_directory, collection_id)
        if directory.exists():
            raise DmwError(
                ErrorCode.CONTENT_STORE_FAILED,
                "A repository for this collection already exists.",
                details={"collection_id": str(collection_id)},
            )
        with _git_errors("create repository"):
            directory.parent.mkdir(parents=True, exist_ok=True)
            repository = pygit2.init_repository(
                str(directory),
                bare=True,
                initial_head=str(branch_reference(self._main_branch_name)),
            )
        return self._store(repository, collection_id, directory)

    def open(self, collection_id: CollectionId) -> Pygit2VersionStore:
        directory = repository_directory(self._root_directory, collection_id)
        if not directory.is_dir():
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The collection has no repository.",
                details={
                    "resource_kind": "collection",
                    "collection_id": str(collection_id),
                },
            )
        with _git_errors("open repository"):
            repository = pygit2.Repository(str(directory))
        return self._store(repository, collection_id, directory)

    def _store(
        self, repository: pygit2.Repository, collection_id: CollectionId, directory: Path
    ) -> Pygit2VersionStore:
        observer = (
            self._observer_factory(collection_id, directory)
            if self._observer_factory is not None
            else None
        )
        return Pygit2VersionStore(
            repository, self._committer, durable=self._durable, observer=observer
        )


@final
class Pygit2VersionStore:
    """`VersionStore` over one `pygit2.Repository`. Use from one thread only."""

    __slots__ = ("_committer", "_durable", "_observer", "_repository")

    def __init__(
        self,
        repository: pygit2.Repository,
        committer: CommitterIdentity,
        *,
        durable: bool = True,
        observer: ReferenceObserver | None = None,
    ) -> None:
        self._observer = observer
        self._durable = durable
        self._repository = repository
        self._committer = committer

    def blob_id_of(self, content: bytes) -> GitObjectId:
        return _object_id(pygit2.hash(content))

    def write_commit(self, new_commit: NewCommit) -> GitObjectId:
        with _git_errors("write commit"):
            base_tree = (
                self._commit(new_commit.tree_base).tree
                if new_commit.tree_base is not None
                else None
            )
            tree_id = self._write_tree(base_tree, self._blobs_by_path(new_commit.changes))
            if tree_id is None:
                tree_id = self._repository.TreeBuilder().write()
            committed_at = int(datetime.now(UTC).timestamp())
            committer = pygit2.Signature(
                self._committer.name, self._committer.email, committed_at, 0
            )
            author = (
                pygit2.Signature(
                    str(new_commit.description.author), self._committer.email, committed_at, 0
                )
                if new_commit.description.author is not None
                else committer
            )
            commit_id = self._repository.create_commit(
                None,
                author,
                committer,
                new_commit.description.message,
                tree_id,
                [_oid(parent) for parent in new_commit.parents],
            )
        return _object_id(commit_id)

    def update_references(self, updates: Sequence[ReferenceUpdate]) -> None:
        ordered_updates = sorted(updates, key=lambda update: update.name)
        with _git_errors("update references"), self._repository.transaction() as transaction:
            for update in ordered_updates:
                try:
                    transaction.lock_ref(str(update.name))
                except (pygit2.GitError, OSError) as error:
                    raise _reference_conflict(update.name, "locked by another writer") from error
            for update in ordered_updates:
                if self.read_reference(update.name) != update.expected:
                    raise _reference_conflict(update.name, "moved since it was read")
            for update in ordered_updates:
                if update.new is None:
                    transaction.remove(str(update.name))
                else:
                    transaction.set_target(
                        str(update.name), _oid(update.new), message=_REFERENCE_LOG_MESSAGE
                    )
        if self._observer is not None:
            self._observer.references_updated(ordered_updates)

    def list_references(self, prefix: str) -> dict[ReferenceName, GitObjectId]:
        with _git_errors("list references"):
            return {
                ReferenceName(reference.name): _object_id(reference.target)
                for reference in self._repository.references.iterator()
                if reference.name.startswith(prefix) and isinstance(reference.target, pygit2.Oid)
            }

    def read_reference(self, name: ReferenceName) -> GitObjectId | None:
        with _git_errors("read reference"):
            reference = self._repository.references.get(str(name))
            if reference is None:
                return None
            target = reference.target
        if not isinstance(target, pygit2.Oid):
            raise DmwError(
                ErrorCode.CONTENT_STORE_FAILED,
                "A DMW reference is symbolic; DMW writes only direct references.",
                details={"reference_name": str(name)},
            )
        return _object_id(target)

    def read_file(self, commit: GitObjectId, path: RepositoryPath) -> StoredFile | None:
        with _git_errors("read file"):
            tree = self._commit(commit).tree
            try:
                entry = tree[path.text]
            except KeyError:
                return None
            if entry.type_str != "blob":
                return None
            return StoredFile(path=path, blob=_object_id(entry.id))

    def read_blob(self, blob: GitObjectId) -> bytes | None:
        with _git_errors("read blob"):
            stored_object: object = self._repository.get(_oid(blob))
            if not isinstance(stored_object, pygit2.Blob):
                return None
            return stored_object.data

    def list_files(self, commit: GitObjectId, directory: RepositoryPath | None) -> list[StoredFile]:
        return sorted(self.iter_files(commit, directory), key=lambda stored_file: stored_file.path)

    def iter_files(
        self, commit: GitObjectId, directory: RepositoryPath | None
    ) -> Iterator[StoredFile]:
        with _git_errors("list files"):
            tree = self._commit(commit).tree
            prefix: _PathSegments = ()
            if directory is not None:
                try:
                    subtree = tree[directory.text]
                except KeyError:
                    return
                if not isinstance(subtree, pygit2.Tree):
                    return
                tree, prefix = subtree, directory.segments
            yield from self._walk_files(tree, prefix)

    def iter_tree_entries(self, commit: GitObjectId) -> Iterator[TreeEntry]:
        with _git_errors("list tree entries"):
            entries = list(self._walk_entries(self._commit(commit).tree, ()))
        return iter(sorted(entries, key=lambda entry: entry.path.encode("utf-8")))

    def commit_object(self, commit: GitObjectId) -> CommitObject | None:
        with _git_errors("read commit object"):
            stored_object: object = self._repository.get(_oid(commit))
            if not isinstance(stored_object, pygit2.Commit):
                return None
            _kind, body = self._repository.odb.read(_oid(commit))
            return CommitObject(tree=_object_id(stored_object.tree_id), body=bytes(body))

    def changed_files(
        self, from_commit: GitObjectId | None, to_commit: GitObjectId
    ) -> list[FileChange]:
        with _git_errors("diff commits"):
            new_tree = self._commit(to_commit).tree
            old_tree = (
                self._commit(from_commit).tree
                if from_commit is not None
                else self._repository[self._repository.TreeBuilder().write()]
            )
            if not isinstance(old_tree, pygit2.Tree):
                raise DmwError(ErrorCode.CONTENT_STORE_FAILED, "The empty tree is not a tree.")
            changes = [
                FileChange(
                    path=RepositoryPath(
                        delta.new_file.path
                        if delta.status != DeltaStatus.DELETED
                        else delta.old_file.path
                    ),
                    kind=_DELTA_KINDS[delta.status],
                    old_blob=(
                        _object_id(delta.old_file.id) if delta.status != DeltaStatus.ADDED else None
                    ),
                    new_blob=(
                        _object_id(delta.new_file.id)
                        if delta.status != DeltaStatus.DELETED
                        else None
                    ),
                )
                for delta in old_tree.diff_to_tree(new_tree).deltas
            ]
        return sorted(changes, key=lambda change: change.path)

    def merge_base(self, first: GitObjectId, second: GitObjectId) -> GitObjectId | None:
        with _git_errors("find merge base"):
            base: pygit2.Oid | None = self._repository.merge_base(_oid(first), _oid(second))
        return _object_id(base) if base is not None else None

    def commit_summary(self, commit: GitObjectId) -> CommitSummary | None:
        with _git_errors("read commit"):
            stored_object: object = self._repository.get(_oid(commit))
            if not isinstance(stored_object, pygit2.Commit):
                return None
            return _summary_of(stored_object)

    def first_parent_history(self, start: GitObjectId, limit: int) -> list[CommitSummary]:
        summaries: list[CommitSummary] = []
        with _git_errors("read history"):
            walker = self._repository.walk(_oid(start), SortMode.TOPOLOGICAL)
            walker.simplify_first_parent()
            for commit in walker:
                if len(summaries) >= limit:
                    break
                summaries.append(_summary_of(commit))
        return summaries

    def _commit(self, commit: GitObjectId) -> pygit2.Commit:
        stored_object: object = self._repository.get(_oid(commit))
        if not isinstance(stored_object, pygit2.Commit):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No commit has this ID in the collection.",
                details={"resource_kind": "collection_version", "commit": str(commit)},
            )
        return stored_object

    def _write_tree(
        self,
        base: pygit2.Tree | None,
        changes: Mapping[_PathSegments, pygit2.Oid | None],
    ) -> pygit2.Oid | None:
        """Write `base` with `changes` applied; `None` if the result is empty.

        Only directories that contain a change are rewritten; all others keep their trees.
        """
        builder = (
            self._repository.TreeBuilder(base)
            if base is not None
            else self._repository.TreeBuilder()
        )
        nested_changes: defaultdict[str, dict[_PathSegments, pygit2.Oid | None]] = defaultdict(dict)
        for segments, blob in changes.items():
            name, *rest = segments
            if rest:
                nested_changes[name][tuple(rest)] = blob
            elif blob is None:
                if builder.get(name) is None:
                    raise DmwError(
                        ErrorCode.INTERNAL_ERROR,
                        "A commit removes a file that does not exist.",
                        details={"path_segment": name},
                    )
                builder.remove(name)
            else:
                builder.insert(name, blob, FileMode.BLOB)
        for name, subtree_changes in nested_changes.items():
            existing = base[name] if base is not None and name in base else None
            if existing is not None and not isinstance(existing, pygit2.Tree):
                raise DmwError(
                    ErrorCode.INTERNAL_ERROR,
                    "A commit writes below a path that is a file.",
                    details={"path_segment": name},
                )
            subtree_id = self._write_tree(existing, subtree_changes)
            if subtree_id is None:
                if existing is not None:
                    builder.remove(name)
            else:
                builder.insert(name, subtree_id, FileMode.TREE)
        if len(builder) == 0:
            return None
        return builder.write()

    def _walk_files(self, tree: pygit2.Tree, prefix: _PathSegments) -> Iterator[StoredFile]:
        # Iterating pygit2.Tree resolves every entry to a Blob/Tree object. Reading
        # raw tree metadata avoids opening document blobs merely to list their IDs.
        raw, offset = tree.read_raw(), 0
        while offset < len(raw):
            separator = raw.index(b" ", offset)
            end = raw.index(b"\0", separator)
            mode = raw[offset:separator]
            name = raw[separator + 1 : end].decode("utf-8")
            oid = pygit2.Oid(raw=raw[end + 1 : end + 21])
            offset = end + 21
            segments = (*prefix, name)
            if mode == b"40000":
                subtree = self._repository[oid]
                if isinstance(subtree, pygit2.Tree):
                    yield from self._walk_files(subtree, segments)
            elif mode in {b"100644", b"100755", b"120000"}:
                yield StoredFile(RepositoryPath("/".join(segments)), _object_id(oid))

    def _walk_entries(self, tree: pygit2.Tree, prefix: _PathSegments) -> Iterator[TreeEntry]:
        """Like `_walk_files`, with every mode kept and each blob's size from its header."""
        raw, offset = tree.read_raw(), 0
        while offset < len(raw):
            separator = raw.index(b" ", offset)
            end = raw.index(b"\0", separator)
            mode = raw[offset:separator].decode("ascii")
            name = raw[separator + 1 : end].decode("utf-8")
            oid = pygit2.Oid(raw=raw[end + 1 : end + 21])
            offset = end + 21
            segments = (*prefix, name)
            if mode == "40000":
                subtree = self._repository[oid]
                if isinstance(subtree, pygit2.Tree):
                    yield from self._walk_entries(subtree, segments)
                continue
            size = 0 if mode == "160000" else self._repository.odb.read_header(oid)[1]
            yield TreeEntry("/".join(segments), mode, _object_id(oid), size)

    def _blobs_by_path(
        self, changes: Sequence[TreeChange | WriteSourceFile]
    ) -> dict[_PathSegments, pygit2.Oid | None]:
        """Store the new blobs; map each changed path to its blob, or `None` to remove it."""
        seen: set[str] = set()
        for change in changes:
            if change.path.text in seen:
                raise DmwError(
                    ErrorCode.INTERNAL_ERROR,
                    "A commit changes the same path twice.",
                    details={"repository_path": change.path.text},
                )
            seen.add(change.path.text)
        contents = [
            change.content for change in changes if isinstance(change, WriteFile | WriteSourceFile)
        ]
        packed = len(contents) >= PACKED_WRITE_MINIMUM
        if packed:
            write_blob_packs(Path(self._repository.path), contents, durable=self._durable)
        blobs: dict[_PathSegments, pygit2.Oid | None] = {}
        for change in changes:
            segments = change.path.segments
            match change:
                case WriteFile(content=content) | WriteSourceFile(content=content):
                    blobs[segments] = (
                        pygit2.hash(content) if packed else self._repository.create_blob(content)
                    )
                case PlaceBlob(blob=blob):
                    blobs[segments] = _oid(blob)
                case RemoveFile():
                    blobs[segments] = None
        return blobs


def _summary_of(commit: pygit2.Commit) -> CommitSummary:
    return CommitSummary(
        commit=_object_id(commit.id),
        parents=tuple(_object_id(parent) for parent in commit.parent_ids),
        message=commit.message,
        author=_user_id_or_none(commit.author.name),
        committed_at=datetime.fromtimestamp(commit.commit_time, tz=UTC),
    )


def _user_id_or_none(text: str) -> UserId | None:
    try:
        return UserId.parse(text)
    except DmwError:
        return None


def _reference_conflict(name: ReferenceName, reason: str) -> DmwError:
    return DmwError(
        ErrorCode.CONTENT_VERSION_CONFLICT,
        f"The reference '{name}' was {reason}; nothing was changed. Read it again and retry.",
        details={"reference_name": str(name), "reason": reason},
    )


@contextmanager
def _git_errors(operation: str) -> Iterator[None]:
    """Turn libgit2 failures into `CONTENT_STORE_FAILED`, keeping the cause for the log."""
    try:
        yield
    except DmwError:
        raise
    except (pygit2.GitError, OSError, ValueError) as error:
        raise DmwError(
            ErrorCode.CONTENT_STORE_FAILED,
            f"The version store failed to {operation}.",
            details={"operation": operation},
            cause=error,
        ) from error


def _oid(object_id: GitObjectId) -> pygit2.Oid:
    return pygit2.Oid(hex=object_id.hexadecimal)


def _object_id(oid: pygit2.Oid) -> GitObjectId:
    return GitObjectId(str(oid))
