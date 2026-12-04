"""The version store port: what project content needs from Git, and nothing more.

Everything here is synchronous: libgit2 blocks on disk. Async callers run it in a worker
thread. A `VersionStore` is one open repository and is used by one thread at a time.

Writes come in two steps. `write_commit` stores objects that nothing points at yet, so it
has no visible effect. `update_references` then makes them visible: one atomic
compare-and-swap over any number of refs (`docs/components/content.md` D-5).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Protocol, override

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    import io
    from collections.abc import Iterator, Sequence
    from datetime import datetime

    from dmw.kernel.ids import CollectionId, UserId
    from dmw.kernel.refs import GitObjectId

_PATH_SEGMENT_PATTERN: Final = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,254}")
_REFERENCE_NAME_PATTERN: Final = re.compile(r"refs/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_.-]+)+")
SOURCE_PATH_SEGMENT: Final = r"[^/\\:\x00-\x1f]+"
"""One name of a source path, as a regular expression: no `/`, `\\`, `:` or control character."""
MAXIMUM_SOURCE_PATH_LENGTH: Final = 1000
_MAXIMUM_SOURCE_SEGMENT_BYTES: Final = 255


@dataclass(frozen=True, slots=True, order=True)
class RepositoryPath:
    """A file's path inside a commit's tree: relative, `/`-separated, no `.` or `..`."""

    text: str

    def __post_init__(self) -> None:
        segments = self.text.split("/")
        if not all(
            _PATH_SEGMENT_PATTERN.fullmatch(segment) is not None and segment not in {".", ".."}
            for segment in segments
        ):
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "A repository path must be relative, '/'-separated and made of plain names.",
                details={"repository_path": self.text},
            )

    @property
    def segments(self) -> tuple[str, ...]:
        return tuple(self.text.split("/"))

    @override
    def __str__(self) -> str:
        return self.text


def is_source_path(text: str) -> bool:
    """Whether `text` names a file of a hosted source as people name their files: relative,
    `/`-separated, no `.` or `..`, no `\\`, `:` or control character, at most 255 bytes a
    name (content.md D-18). The connector checks the same before it writes a staged file."""
    return 0 < len(text) <= MAXIMUM_SOURCE_PATH_LENGTH and all(
        segment not in {"", ".", ".."}
        and len(segment.encode("utf-8")) <= _MAXIMUM_SOURCE_SEGMENT_BYTES
        and not any(
            character in "\\:" or unicodedata.category(character) == "Cc" for character in segment
        )
        for segment in text.split("/")
    )


_HFS_IGNORED: Final = re.compile("[\u200c-\u200f\u202a-\u202e\u206a-\u206f\ufeff]")
"""The code points HFS+ leaves out of a name, which libgit2 skips when it compares one."""


def names_git_folder(segment: str) -> bool:
    """Whether `segment` names Git's own folder, which the version store refuses as a tree
    entry (libgit2 v1.9.2 `validate_dotgit_ntfs` and `validate_dotgit_hfs`; a native macOS
    install applies both): `.git` in any case, with trailing dots or spaces, as its short
    name `git~1`, or with code points HFS+ ignores anywhere in it. A folder copied from a
    Git checkout holds one; its files are Git's, not documents."""
    return segment.rstrip(". ").casefold() in {".git", "git~1"} or (
        _HFS_IGNORED.sub("", segment).casefold() == ".git"
    )


@dataclass(frozen=True, slots=True, order=True)
class SourceFilePath:
    """A file's path in a hosted source, as one is written. Wider than `RepositoryPath`, whose
    plain names DMW's own items use: an uploaded folder keeps names with spaces or umlauts.
    Narrower than `is_source_path` by Git's own folder, which the store cannot write."""

    text: str

    def __post_init__(self) -> None:
        if any(names_git_folder(segment) for segment in self.text.split("/")):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Git keeps its own data in '.git', so no source holds a file there. Upload "
                "the folder without it, or import the repository from its address.",
                details={"field": "path", "rule": "git_folder", "path": self.text[:200]},
            )
        if not is_source_path(self.text):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A source path is relative and '/'-separated, without '.', '..', '\\', ':' "
                "or control characters.",
                details={"field": "path", "rule": "source_path", "path": self.text[:200]},
            )

    @property
    def segments(self) -> tuple[str, ...]:
        return tuple(self.text.split("/"))

    @override
    def __str__(self) -> str:
        return self.text


@dataclass(frozen=True, slots=True, order=True)
class ReferenceName:
    """A full Git ref name, such as `refs/heads/main`."""

    text: str

    def __post_init__(self) -> None:
        if _REFERENCE_NAME_PATTERN.fullmatch(self.text) is None or ".." in self.text:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "A reference name must start with 'refs/' and contain only plain names.",
                details={"reference_name": self.text},
            )

    @override
    def __str__(self) -> str:
        return self.text


@dataclass(frozen=True, slots=True)
class WriteFile:
    """Store `content` as a new blob at `path`, replacing what was there."""

    path: RepositoryPath
    content: bytes


@dataclass(frozen=True, slots=True)
class PlaceBlob:
    """Put an existing blob at `path`, replacing what was there. Used by merges."""

    path: RepositoryPath
    blob: GitObjectId


@dataclass(frozen=True, slots=True)
class RemoveFile:
    """Remove the file at `path`; it must exist."""

    path: RepositoryPath


type TreeChange = WriteFile | PlaceBlob | RemoveFile


@dataclass(frozen=True, slots=True)
class WriteSourceFile:
    """Store `content` at a hosted source's `path`, which may name files as people do
    (an upload, content.md D-18). Only a commit takes it; items never do."""

    path: SourceFilePath
    content: bytes


@dataclass(frozen=True, slots=True)
class PlaceSourceBlob:
    """Put an already-stored blob at a hosted source's `path` (streamed uploads, D-18)."""

    path: SourceFilePath
    blob: GitObjectId


@dataclass(frozen=True, slots=True)
class CommitDescription:
    """Why a commit was made and by whom. `author` `None` means the server itself.

    Only the user ID is written, never a name or e-mail address, so repositories hold no
    personal data.
    """

    message: str
    author: UserId | None


@dataclass(frozen=True, slots=True)
class NewCommit:
    """A commit to write: the tree of `tree_base` (or an empty tree) with `changes` applied."""

    parents: tuple[GitObjectId, ...]
    tree_base: GitObjectId | None
    changes: tuple[TreeChange | WriteSourceFile | PlaceSourceBlob, ...]
    description: CommitDescription
    committed_at: datetime | None = None
    """When the commit says it was made; now if `None`. A fixed time makes the same commit
    one ID however often it is written."""


@dataclass(frozen=True, slots=True)
class StoredFile:
    """A file in a commit's tree."""

    path: RepositoryPath
    blob: GitObjectId


@dataclass(frozen=True, slots=True)
class TreeEntry:
    """One non-directory entry of a commit's tree as Git stores it, for an exact transfer
    of a source version (processes.md P-6). `path` is any Git path, dotfiles included, so it
    is plain text, not a `RepositoryPath`. `mode` is `100644`, `100755`, `120000` (link) or
    `160000` (a submodule's commit, `size` 0)."""

    path: str
    mode: str
    object_id: GitObjectId
    size: int


@dataclass(frozen=True, slots=True)
class CommitObject:
    """A commit as Git hashes it: its root tree and the object's body, so a receiver can
    check the commit ID itself."""

    tree: GitObjectId
    body: bytes


class FileChangeKind(StrEnum):
    ADDED = "added"
    MODIFIED = "modified"
    REMOVED = "removed"


@dataclass(frozen=True, slots=True)
class FileChange:
    """How one file differs between two commits."""

    path: RepositoryPath
    kind: FileChangeKind
    old_blob: GitObjectId | None
    new_blob: GitObjectId | None


@dataclass(frozen=True, slots=True)
class ReferenceUpdate:
    """Move `name` from `expected` to `new`. `None` as expected: the ref must not exist;
    `None` as new: delete it. `new` equal to `expected` writes nothing: the ref is only
    locked and checked, so the update is ordered against every writer of that ref."""

    name: ReferenceName
    expected: GitObjectId | None
    new: GitObjectId | None

    @property
    def moves(self) -> bool:
        return self.new != self.expected


@dataclass(frozen=True, slots=True)
class CommitSummary:
    """What the history shows about one commit."""

    commit: GitObjectId
    parents: tuple[GitObjectId, ...]
    message: str
    author: UserId | None
    committed_at: datetime


class UnreadableReferencesError(DmwError):
    """`CONTENT_STORE_FAILED`: refs stored on disk that the store cannot read, so it cannot
    list them. libgit2 on Windows cannot read a ref whose path passes MAX_PATH; its listing
    stops there without an error. `references` names the unreadable refs."""

    def __init__(self, references: Sequence[str]) -> None:
        super().__init__(
            ErrorCode.CONTENT_STORE_FAILED,
            "The version store cannot read every reference, so it cannot list them.",
            details={"operation": "list references", "unreadable_references": list(references)},
        )
        self.references = tuple(references)


class VersionStore(Protocol):
    """One open Git repository."""

    def blob_id_of(self, content: bytes) -> GitObjectId:
        """The blob ID `content` would get, without storing it."""
        ...

    def store_blob_stream(self, stream: io.IOBase, *, size: int) -> GitObjectId:
        """Stream `size` bytes from `stream` into the object database as a blob without
        buffering it whole."""
        ...

    def write_commit(self, new_commit: NewCommit) -> GitObjectId:
        """Store the commit and its new trees and blobs. Nothing points at it yet."""
        ...

    def update_references(self, updates: Sequence[ReferenceUpdate]) -> None:
        """Apply all updates atomically if every ref holds its expected value; otherwise
        apply none and raise `CONTENT_VERSION_CONFLICT`. Every named ref is locked for the
        whole call, also one only checked; a ref another writer locked is the same conflict."""
        ...

    def read_reference(self, name: ReferenceName) -> GitObjectId | None: ...

    def can_hold_reference(self, name: ReferenceName) -> bool:
        """Whether a ref under `name` could be read and written here. Git may write refs
        this store refuses: libgit2 on Windows refuses paths longer than MAX_PATH."""
        ...

    def list_references(self, prefix: str) -> dict[ReferenceName, GitObjectId]:
        """Every direct ref whose name starts with `prefix`, such as `refs/heads/`. Complete
        or not at all: `UnreadableReferencesError` if a ref under `prefix` cannot be read."""
        ...

    def read_file(self, commit: GitObjectId, path: RepositoryPath) -> StoredFile | None: ...

    def read_blob(self, blob: GitObjectId) -> bytes | None:
        """The blob's exact bytes, or `None` if no blob has this ID."""
        ...

    def open_blob_stream(
        self, blob: GitObjectId, *, chunk_size: int = 65_536
    ) -> Iterator[bytes] | None:
        """Stream the blob's bytes in chunks without buffering a large loose blob whole,
        or `None` if no blob has this ID."""
        ...

    def list_files(self, commit: GitObjectId, directory: RepositoryPath | None) -> list[StoredFile]:
        """Every file under `directory` (the whole tree for `None`), sorted by path."""
        ...

    def iter_files(
        self, commit: GitObjectId, directory: RepositoryPath | None
    ) -> Iterator[StoredFile]:
        """Walk files without materializing the tree's file-reference list."""
        ...

    def iter_tree_entries(self, commit: GitObjectId) -> Iterator[TreeEntry]:
        """Every non-directory entry of the commit's tree with its mode and size, sorted by
        the path's bytes."""
        ...

    def commit_object(self, commit: GitObjectId) -> CommitObject | None:
        """The commit's tree and raw body; `None` if no commit has this ID."""
        ...

    def changed_files(
        self, from_commit: GitObjectId | None, to_commit: GitObjectId
    ) -> list[FileChange]:
        """How `to_commit`'s tree differs from `from_commit`'s (or an empty tree), by path."""
        ...

    def merge_base(self, first: GitObjectId, second: GitObjectId) -> GitObjectId | None: ...

    def commit_summary(self, commit: GitObjectId) -> CommitSummary | None:
        """`None` if no commit has this ID."""
        ...

    def first_parent_history(self, start: GitObjectId, limit: int) -> list[CommitSummary]:
        """`start` and its first-parent ancestors, newest first, at most `limit`."""
        ...


class ReferenceObserver(Protocol):
    """Told after a store's refs moved (the host's event log, SC-28). Called from the
    writer's thread once the move is durable; a failure here never undoes it."""

    def references_updated(self, updates: Sequence[ReferenceUpdate]) -> None: ...


class VersionStoreProvider(Protocol):
    """Creates and opens repositories. Every call returns a fresh `VersionStore`."""

    def create(self, collection_id: CollectionId) -> VersionStore:
        """Create an empty repository; `CONTENT_STORE_FAILED` if one already exists."""
        ...

    def open(self, collection_id: CollectionId) -> VersionStore:
        """Open an existing repository; `RESOURCE_NOT_FOUND` if there is none."""
        ...
