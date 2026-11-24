"""Uploads into a hosted source: the files of one local folder, read from an uncompressed
POSIX tar, become one commit of the source's `main` (content.md D-18, ADR-0022: "a source
push/import commits to DMW's primary host").

The commit's tree is exactly the uploaded files, so the source always holds the folder as it
was last uploaded. Its `ref_updated` event (origin `api`) starts the corpus's update like
any other movement.
"""

from __future__ import annotations

import io
import shutil
from bisect import bisect_left
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, override

from dmw.content.git_host.model import RefOrigin
from dmw.content.git_host.ref_events import RefEventContext, ref_event_context
from dmw.content.versioning.ports import (
    NewCommit,
    PlaceSourceBlob,
    ReferenceUpdate,
    SourceFilePath,
    WriteSourceFile,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.content.versioning.ports import CommitDescription, ReferenceName, VersionStore
    from dmw.kernel.refs import GitObjectId

type UploadedFile = tuple[SourceFilePath, bytes]

MAXIMUM_UPLOADED_FILES: Final = 20_000
"""More files than any folder of documents a team uploads by hand; bounds the tree."""
_BLOCK_SIZE: Final = 512
_ZERO_BLOCK: Final = b"\x00" * _BLOCK_SIZE
_MAXIMUM_EXTENSION_BYTES: Final = 64 * 1024
"""Largest PAX (`x`) or GNU long-name (`L`) payload allowed."""
_MAXIMUM_CONSECUTIVE_EXTENSIONS: Final = 4
_MAXIMUM_ARCHIVE_MEMBERS: Final = MAXIMUM_UPLOADED_FILES * 3
"""Bounds every tar header (regular files, directories and extensions) in one archive."""
_EXTENSION_TYPES: Final = frozenset({b"x", b"L"})
_ALLOWED_HEADER_TYPES: Final = frozenset({b"0", b"\x00", b"5"}) | _EXTENSION_TYPES
_ZERO_CHECK_CHUNK_BYTES: Final = 65_536
_ALLOCATION_PER_FILE: Final = 8192
"""A file's loose object and its share of the trees, rounded up to file-system blocks."""
_ALLOCATION_PER_COMMIT: Final = 65_536
"""The commit, its ref and its log entries."""


@dataclass(frozen=True, slots=True)
class UploadLimits:
    """What bounds one local folder upload: the `content.hosting` settings of the same names
    (configuration_defaults.toml). The HTTP layer stages within the first five; the archive's
    shape and the repository's disk are checked here, before any blob is written."""

    maximum_bytes: int
    staging_bytes: int
    """All active uploads' staged bytes together."""
    maximum_active: int
    """Uploads being received at once."""
    receive_deadline_seconds: int
    """Longest one upload's body may take to arrive, however steadily it trickles."""
    minimum_free_disk_bytes: int
    """Free space the repositories' disk, where bodies are staged too, keeps after an upload."""
    maximum_folders: int
    """Folders the upload's files lie in, which become Git trees."""
    maximum_path_segments: int
    """All path components of all files together; bounds the tree writes as well."""


class DiskHeadroom:
    """The repositories' disk, on which upload bodies are staged too, and the bytes promised
    to upload writes that are not on it yet: a body being received, a commit being written.
    A promise that would leave less than `minimum_free_disk_bytes` free is refused
    (`dependency_unavailable`): the server is shared. One per server, so uploads at once see
    each other's promises; claims run on its event loop, with no await between check and
    count."""

    __slots__ = ("_directory", "_minimum_free_bytes", "_promised")

    def __init__(self, directory: Path, minimum_free_bytes: int) -> None:
        self._directory = directory
        self._minimum_free_bytes = minimum_free_bytes
        self._promised = 0

    @property
    def directory(self) -> Path:
        return self._directory

    def claim(self, amount: int) -> None:
        free = shutil.disk_usage(_existing(self._directory)).free
        if free - self._promised - amount < self._minimum_free_bytes:
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                "The server's disk is too full for this upload. Try again later, or ask the "
                "person who runs DMW to free space.",
                details={
                    "setting": "content.hosting.minimum_free_disk_bytes",
                    "limit": self._minimum_free_bytes,
                    "rule": "free_disk_floor",
                },
            )
        self._promised += amount

    def release(self, amount: int) -> None:
        self._promised = max(0, self._promised - amount)


def _existing(directory: Path) -> Path:
    while not directory.exists() and directory.parent != directory:
        directory = directory.parent
    return directory


def publication_bytes(manifest: UploadManifest) -> int:
    """An upper bound of what publishing `manifest` writes: every file stored loose (zlib adds
    well under 1 % to incompressible data), its blocks, the trees and the commit."""
    content = sum(entry.size for entry in manifest.entries)
    return (
        content
        + content // 100
        + len(manifest.entries) * _ALLOCATION_PER_FILE
        + _ALLOCATION_PER_COMMIT
    )


@dataclass(frozen=True, slots=True)
class UploadEntry:
    """One validated regular file inside an uncompressed tar archive."""

    path: SourceFilePath
    offset: int
    size: int


@dataclass(frozen=True, slots=True)
class UploadManifest:
    """Validated, sorted, collision-free entries of one tar archive."""

    entries: tuple[UploadEntry, ...]


def read_upload_archive(body: bytes, limits: UploadLimits) -> tuple[UploadedFile, ...]:
    """The regular files of an uncompressed tar, by path. Folders are implied by the paths;
    links, devices, sparse files, duplicate paths, path-prefix collisions and an empty
    archive are refused (`invalid_value`)."""
    manifest = _parse_tar_stream(io.BytesIO(body), len(body), limits)
    return tuple(
        (entry.path, body[entry.offset : entry.offset + entry.size]) for entry in manifest.entries
    )


def parse_upload_archive(archive_path: Path, limits: UploadLimits) -> UploadManifest:
    """Validate an uncompressed tar on disk in one bounded pass without buffering file bodies."""
    archive_size = archive_path.stat().st_size
    with archive_path.open("rb") as raw:
        return _parse_tar_stream(raw, archive_size, limits)


def _parse_tar_stream(
    raw: io.BufferedIOBase | io.BytesIO, archive_size: int, limits: UploadLimits
) -> UploadManifest:
    """Parse raw 512-byte POSIX/PAX tar blocks into a validated manifest. Rejects unsupported
    extensions (including global PAX `g` and Solaris `X`), oversized metadata, negative or
    truncated sizes, missing zero end blocks, trailing garbage, duplicates and path conflicts."""
    if archive_size < 2 * _BLOCK_SIZE:
        raise _refused(_Refusal.ARCHIVE)
    offset = 0
    headers = 0
    consecutive_extensions = 0
    pending_path: str | None = None
    pending_size: int | None = None
    seen: set[str] = set()
    entries: list[UploadEntry] = []
    path_segments = 0
    while offset < archive_size:
        raw.seek(offset)
        block = raw.read(_BLOCK_SIZE)
        if len(block) != _BLOCK_SIZE:
            raise _refused(_Refusal.ARCHIVE)
        if block == _ZERO_BLOCK:
            _finish_eof(raw, consecutive_extensions=consecutive_extensions)
            return _finalized_manifest(entries, limits)
        _verify_header_checksum(block)
        size = _parse_tar_size(block[124:136])
        typeflag = block[156:157]
        if typeflag not in _ALLOWED_HEADER_TYPES:
            raise _refused(_Refusal.MEMBER_KIND)
        headers += 1
        if headers > _MAXIMUM_ARCHIVE_MEMBERS:
            raise _refused(_Refusal.FILE_COUNT, MAXIMUM_UPLOADED_FILES)
        if typeflag in _EXTENSION_TYPES:
            consecutive_extensions += 1
            pending_path, pending_size = _read_extension(
                raw,
                typeflag=typeflag,
                size=size,
                payload_end=offset + _BLOCK_SIZE + size,
                archive_size=archive_size,
                consecutive=consecutive_extensions,
                current_path=pending_path,
                current_size=pending_size,
            )
            effective_size = size
        else:
            effective_size = pending_size if pending_size is not None else size
            if typeflag in {b"0", b"\x00"}:
                entry = _build_file_entry(
                    block,
                    pending_path=pending_path,
                    data_offset=offset + _BLOCK_SIZE,
                    size=effective_size,
                    archive_size=archive_size,
                    seen=seen,
                )
                entries.append(entry)
                path_segments += entry.path.text.count("/") + 1
                if path_segments > limits.maximum_path_segments:
                    raise _refused(_Refusal.PATH_SEGMENTS, limits.maximum_path_segments)
            pending_path = None
            pending_size = None
            consecutive_extensions = 0
        padded = ((effective_size + _BLOCK_SIZE - 1) // _BLOCK_SIZE) * _BLOCK_SIZE
        offset += _BLOCK_SIZE + padded
        if offset > archive_size:
            raise _refused(_Refusal.ARCHIVE)
    raise _refused(_Refusal.ARCHIVE)


def _finish_eof(raw: io.BufferedIOBase | io.BytesIO, *, consecutive_extensions: int) -> None:
    if consecutive_extensions > 0:
        raise _refused(_Refusal.ARCHIVE)
    if raw.read(_BLOCK_SIZE) != _ZERO_BLOCK:
        raise _refused(_Refusal.ARCHIVE)
    while chunk := raw.read(_ZERO_CHECK_CHUNK_BYTES):
        if any(chunk):
            raise _refused(_Refusal.ARCHIVE)


def _finalized_manifest(entries: list[UploadEntry], limits: UploadLimits) -> UploadManifest:
    if not entries:
        raise _refused(_Refusal.EMPTY)
    ordered = sorted(entries, key=lambda entry: entry.path.text)
    names = [entry.path.text for entry in ordered]
    if _folder_count(names) > limits.maximum_folders:
        raise _refused(_Refusal.FOLDER_COUNT, limits.maximum_folders)
    for index, name in enumerate(names):
        prefix = f"{name}/"
        pos = bisect_left(names, prefix, lo=index + 1)
        if pos < len(names) and names[pos].startswith(prefix):
            raise _refused(_Refusal.PATH_CONFLICT)
    return UploadManifest(tuple(ordered))


def _folder_count(sorted_names: Sequence[str]) -> int:
    """The folders that sorted file paths imply. Paths that share a folder sort next to each
    other, so each path adds the folders it does not share with the one before."""
    folders = 0
    previous: list[str] = []
    for name in sorted_names:
        parents = name.split("/")[:-1]
        shared = 0
        for mine, theirs in zip(parents, previous, strict=False):
            if mine != theirs:
                break
            shared += 1
        folders += len(parents) - shared
        previous = parents
    return folders


def _build_file_entry(  # noqa: PLR0913 - one file's validated tar metadata
    block: bytes,
    *,
    pending_path: str | None,
    data_offset: int,
    size: int,
    archive_size: int,
    seen: set[str],
) -> UploadEntry:
    if size < 0 or data_offset + size > archive_size:
        raise _refused(_Refusal.ARCHIVE)
    raw_name = pending_path if pending_path is not None else _ustar_name(block)
    name = raw_name.removeprefix("./")
    if name in seen:
        raise _refused(_Refusal.DUPLICATE_PATH)
    if len(seen) == MAXIMUM_UPLOADED_FILES:
        raise _refused(_Refusal.FILE_COUNT, MAXIMUM_UPLOADED_FILES)
    path = SourceFilePath(name)
    seen.add(name)
    return UploadEntry(path=path, offset=data_offset, size=size)


def _ustar_name(block: bytes) -> str:
    raw_name = block[0:100].split(b"\x00", 1)[0]
    raw_prefix = block[345:500].split(b"\x00", 1)[0] if block[257:262] == b"ustar" else b""
    try:
        name = raw_name.decode("utf-8")
        prefix = raw_prefix.decode("utf-8")
    except UnicodeDecodeError as error:
        raise _refused(_Refusal.ARCHIVE) from error
    return f"{prefix}/{name}" if prefix else name


def _read_extension(  # noqa: PLR0913 - tar extension bounds checked together
    raw: io.BufferedIOBase | io.BytesIO,
    *,
    typeflag: bytes,
    size: int,
    payload_end: int,
    archive_size: int,
    consecutive: int,
    current_path: str | None,
    current_size: int | None,
) -> tuple[str | None, int | None]:
    if (
        consecutive > _MAXIMUM_CONSECUTIVE_EXTENSIONS
        or size > _MAXIMUM_EXTENSION_BYTES
        or payload_end > archive_size
    ):
        raise _refused(_Refusal.ARCHIVE)
    payload = raw.read(size)
    if len(payload) != size:
        raise _refused(_Refusal.ARCHIVE)
    if typeflag == b"L":
        try:
            long_name = payload.rstrip(b"\x00").decode("utf-8")
        except UnicodeDecodeError as error:
            raise _refused(_Refusal.ARCHIVE) from error
        return long_name, current_size
    pax_path, pax_size = _parse_pax_extension(payload)
    return (
        pax_path if pax_path is not None else current_path,
        pax_size if pax_size is not None else current_size,
    )


def _verify_header_checksum(block: bytes) -> None:
    raw_field = block[148:156].rstrip(b"\x00 ").lstrip(b" ")
    if not raw_field or any(byte not in b"01234567" for byte in raw_field):
        raise _refused(_Refusal.ARCHIVE)
    expected = int(raw_field, 8)
    unsigned = sum(block[:148]) + 8 * 32 + sum(block[156:])
    if expected == unsigned:
        return
    signed = (
        sum(byte - 256 if byte >= 128 else byte for byte in block[:148])
        + 8 * 32
        + sum(byte - 256 if byte >= 128 else byte for byte in block[156:])
    )
    if expected != signed:
        raise _refused(_Refusal.ARCHIVE)


def _parse_tar_size(field: bytes) -> int:
    if field[0] & 0x80:
        if field[0] == 0xFF:
            raise _refused(_Refusal.ARCHIVE)
        return int.from_bytes(bytes([field[0] & 0x7F]) + field[1:], "big")
    stripped = field.strip(b"\x00 ")
    if not stripped:
        return 0
    if any(byte not in b"01234567" for byte in stripped):
        raise _refused(_Refusal.ARCHIVE)
    return int(stripped, 8)


def _parse_pax_extension(payload: bytes) -> tuple[str | None, int | None]:
    """Parse one per-file PAX `x` payload: reject sparse records and negative sizes; return
    any `path` and `size` overrides."""
    path_override: str | None = None
    size_override: int | None = None
    position = 0
    total = len(payload)
    while position < total:
        space = payload.find(b" ", position)
        if space <= position:
            raise _refused(_Refusal.ARCHIVE)
        length_bytes = payload[position:space]
        if not length_bytes.isdigit() or len(length_bytes) > 10:
            raise _refused(_Refusal.ARCHIVE)
        record_length = int(length_bytes)
        end = position + record_length
        if record_length <= space - position + 1 or end > total or payload[end - 1 : end] != b"\n":
            raise _refused(_Refusal.ARCHIVE)
        record = payload[space + 1 : end - 1]
        key, sep, value = record.partition(b"=")
        if not sep:
            raise _refused(_Refusal.ARCHIVE)
        if key.startswith(b"GNU.sparse."):
            raise _refused(_Refusal.MEMBER_KIND)
        if key == b"path":
            try:
                path_override = value.decode("utf-8")
            except UnicodeDecodeError as error:
                raise _refused(_Refusal.ARCHIVE) from error
        elif key == b"size":
            if not value.isdigit() or len(value) > 20:
                raise _refused(_Refusal.ARCHIVE)
            size_override = int(value)
        position = end
    return path_override, size_override


class _BoundedFileSlice(io.RawIOBase):
    """Read-only view over `size` bytes starting at the stream's current offset."""

    def __init__(self, stream: io.BufferedReader, size: int) -> None:
        self._stream = stream
        self._remaining = size

    @override
    def readable(self) -> bool:
        return True

    @override
    def read(self, size: int = -1) -> bytes:
        if self._remaining <= 0:
            return b""
        want = self._remaining if size < 0 else min(self._remaining, size)
        chunk = self._stream.read(want)
        self._remaining -= len(chunk)
        return chunk


def publish_upload(
    store: VersionStore,
    main: ReferenceName,
    files: Sequence[UploadedFile],
    description: CommitDescription,
) -> GitObjectId | None:
    """Commit exactly `files` on `main` and move it, compare-and-swap, with origin `api`.
    `None` if `main` holds these files already. Blocking; the host holds the write lock."""
    changes = tuple(WriteSourceFile(path, content) for path, content in files)
    return _publish_changes(store, main, changes, description)


def publish_upload_archive(
    store: VersionStore,
    main: ReferenceName,
    archive_path: Path,
    manifest: UploadManifest,
    description: CommitDescription,
) -> GitObjectId | None:
    """Stream each validated entry of `manifest` straight from `archive_path` into Git blobs,
    then commit them on `main` with origin `api`. `None` if `main` holds these files already."""
    placed: list[PlaceSourceBlob] = []
    with archive_path.open("rb") as raw:
        for entry in manifest.entries:
            raw.seek(entry.offset)
            blob = store.store_blob_stream(_BoundedFileSlice(raw, entry.size), size=entry.size)
            placed.append(PlaceSourceBlob(entry.path, blob))
    return _publish_changes(store, main, tuple(placed), description)


def _publish_changes(
    store: VersionStore,
    main: ReferenceName,
    changes: tuple[WriteSourceFile, ...] | tuple[PlaceSourceBlob, ...],
    description: CommitDescription,
) -> GitObjectId | None:
    head = store.read_reference(main)
    commit = store.write_commit(
        NewCommit(
            parents=() if head is None else (head,),
            tree_base=None,
            changes=changes,
            description=description,
        )
    )
    if head is not None and _tree_of(store, commit) == _tree_of(store, head):
        return None
    with ref_event_context(RefEventContext(actor=description.author, origin=RefOrigin.API)):
        store.update_references([ReferenceUpdate(main, head, commit)])
    return commit


def _tree_of(store: VersionStore, commit: GitObjectId) -> GitObjectId | None:
    described = store.commit_object(commit)
    return None if described is None else described.tree


class _Refusal(StrEnum):
    ARCHIVE = "An upload is an uncompressed tar of the files."
    MEMBER_KIND = "An upload holds readable files and folders only."
    DUPLICATE_PATH = "An upload names a file twice."
    PATH_CONFLICT = "An upload cannot place a file both as a file and as a folder."
    FILE_COUNT = "An upload holds too many files."
    FOLDER_COUNT = "An upload holds too many folders."
    PATH_SEGMENTS = "An upload's paths are nested too deeply for its number of files."
    EMPTY = "An upload holds at least one file."


def _refused(reason: _Refusal, limit: int | None = None) -> DmwError:
    details: dict[str, JsonValue] = {"field": "upload", "rule": reason.name.lower()}
    if limit is not None:
        details["limit"] = limit
    return DmwError(ErrorCode.INVALID_VALUE, reason.value, details=details)
