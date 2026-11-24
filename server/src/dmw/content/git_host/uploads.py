"""Uploads into a hosted source: the files of one local folder, read from an uncompressed
POSIX tar, become one commit of the source's `main` (content.md D-18, ADR-0022: "a source
push/import commits to DMW's primary host").

The commit's tree is exactly the uploaded files, so the source always holds the folder as it
was last uploaded. Its `ref_updated` event (origin `api`) starts the corpus's update like
any other movement.
"""

from __future__ import annotations

import io
import tarfile
from enum import StrEnum
from typing import TYPE_CHECKING, Final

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
"""Largest PAX or GNU extension payload allowed before tarfile reads it into memory."""
_MAXIMUM_CONSECUTIVE_EXTENSIONS: Final = 4
_MAXIMUM_ARCHIVE_MEMBERS: Final = MAXIMUM_UPLOADED_FILES * 3
"""Bounds every tar header (regular files, directories and extensions) in one archive."""
_EXTENSION_TYPES: Final = frozenset({b"x", b"g", b"X", b"L", b"K"})
_ALLOWED_HEADER_TYPES: Final = frozenset({b"0", b"\x00", b"5"}) | _EXTENSION_TYPES
_ZERO_CHECK_CHUNK_BYTES: Final = 65_536


def read_upload_archive(body: bytes) -> tuple[UploadedFile, ...]:
    """The regular files of an uncompressed tar, by path. Folders are implied by the paths;
    links, devices, sparse files (whose size is not bounded by the body's), duplicate paths
    and an empty archive are refused (`invalid_value`)."""
    _scan_tar_stream(io.BytesIO(body), len(body))
    try:
        return _read_archive(body)
    except tarfile.TarError as error:
        raise _refused(_Refusal.ARCHIVE) from error


def validate_upload_archive(archive_path: Path) -> int:
    """Validate an uncompressed tar on disk without buffering file bodies in memory.
    Returns the number of regular files."""
    archive_size = archive_path.stat().st_size
    with archive_path.open("rb") as raw:
        _scan_tar_stream(raw, archive_size)
    try:
        return _validate_archive(archive_path, archive_size)
    except tarfile.TarError as error:
        raise _refused(_Refusal.ARCHIVE) from error


def _read_archive(body: bytes) -> tuple[UploadedFile, ...]:
    files: dict[str, UploadedFile] = {}
    dir_prefixes: set[str] = set()
    with tarfile.open(fileobj=io.BytesIO(body), mode="r|") as archive:
        for member in archive:
            if member.isdir():
                continue
            name, path = _checked_member(
                member, seen=files, dir_prefixes=dir_prefixes, archive_size=len(body)
            )
            content = archive.extractfile(member)
            if content is None:
                raise _refused(_Refusal.MEMBER_KIND)
            files[name] = (path, content.read())
    if not files:
        raise _refused(_Refusal.EMPTY)
    return tuple(files[name] for name in sorted(files))


def _validate_archive(archive_path: Path, archive_size: int) -> int:
    seen: set[str] = set()
    dir_prefixes: set[str] = set()
    with tarfile.open(archive_path, mode="r|") as archive:
        for member in archive:
            if member.isdir():
                continue
            name, _ = _checked_member(
                member, seen=seen, dir_prefixes=dir_prefixes, archive_size=archive_size
            )
            seen.add(name)
    if not seen:
        raise _refused(_Refusal.EMPTY)
    return len(seen)


def _checked_member(
    member: tarfile.TarInfo,
    *,
    seen: set[str] | dict[str, UploadedFile] | dict[str, PlaceSourceBlob],
    dir_prefixes: set[str],
    archive_size: int,
) -> tuple[str, SourceFilePath]:
    if not member.isreg() or member.issparse():
        raise _refused(_Refusal.MEMBER_KIND)
    if member.size < 0 or member.offset_data < 0 or member.offset_data + member.size > archive_size:
        raise _refused(_Refusal.ARCHIVE)
    name = member.name.removeprefix("./")
    if name in seen:
        raise _refused(_Refusal.DUPLICATE_PATH)
    if len(seen) == MAXIMUM_UPLOADED_FILES:
        raise _refused(_Refusal.FILE_COUNT)
    path = SourceFilePath(name)
    ancestors = _proper_ancestors(path)
    if name in dir_prefixes or any(ancestor in seen for ancestor in ancestors):
        raise _refused(_Refusal.PATH_CONFLICT)
    dir_prefixes.update(ancestors)
    return name, path


def _proper_ancestors(path: SourceFilePath) -> tuple[str, ...]:
    segments = path.segments
    if len(segments) <= 1:
        return ()
    return tuple("/".join(segments[:depth]) for depth in range(1, len(segments)))


def _scan_tar_stream(raw: io.BufferedIOBase | io.BytesIO, archive_size: int) -> None:
    """Pre-scan raw 512-byte tar blocks before tarfile parses any PAX/GNU extension into RAM:
    bounds extension sizes and nesting, counts all headers, refuses negative/truncated sizes
    and unsupported member kinds, and requires the two zero end-of-archive blocks."""
    if archive_size < 2 * _BLOCK_SIZE:
        raise _refused(_Refusal.ARCHIVE)
    offset = 0
    headers = 0
    consecutive_extensions = 0
    pending_pax_size: int | None = None
    while offset < archive_size:
        raw.seek(offset)
        block = raw.read(_BLOCK_SIZE)
        if len(block) != _BLOCK_SIZE:
            raise _refused(_Refusal.ARCHIVE)
        if block == _ZERO_BLOCK:
            if consecutive_extensions > 0:
                raise _refused(_Refusal.ARCHIVE)
            if raw.read(_BLOCK_SIZE) != _ZERO_BLOCK:
                raise _refused(_Refusal.ARCHIVE)
            _require_only_trailing_zeros(raw)
            return
        _verify_header_checksum(block)
        size = _parse_tar_size(block[124:136])
        typeflag = block[156:157]
        if typeflag not in _ALLOWED_HEADER_TYPES:
            raise _refused(_Refusal.MEMBER_KIND)
        headers += 1
        if headers > _MAXIMUM_ARCHIVE_MEMBERS:
            raise _refused(_Refusal.FILE_COUNT)
        if typeflag in _EXTENSION_TYPES:
            consecutive_extensions += 1
            pending_pax_size = _scan_extension(
                raw,
                typeflag=typeflag,
                size=size,
                payload_end=offset + _BLOCK_SIZE + size,
                archive_size=archive_size,
                consecutive=consecutive_extensions,
                current_pax_size=pending_pax_size,
            )
            effective_size = size
        else:
            effective_size = pending_pax_size if pending_pax_size is not None else size
            pending_pax_size = None
            consecutive_extensions = 0
        padded = ((effective_size + _BLOCK_SIZE - 1) // _BLOCK_SIZE) * _BLOCK_SIZE
        offset += _BLOCK_SIZE + padded
        if offset > archive_size:
            raise _refused(_Refusal.ARCHIVE)
    raise _refused(_Refusal.ARCHIVE)


def _scan_extension(  # noqa: PLR0913 - tar extension bounds checked together
    raw: io.BufferedIOBase | io.BytesIO,
    *,
    typeflag: bytes,
    size: int,
    payload_end: int,
    archive_size: int,
    consecutive: int,
    current_pax_size: int | None,
) -> int | None:
    if (
        consecutive > _MAXIMUM_CONSECUTIVE_EXTENSIONS
        or size > _MAXIMUM_EXTENSION_BYTES
        or payload_end > archive_size
    ):
        raise _refused(_Refusal.ARCHIVE)
    if typeflag in {b"x", b"g"}:
        pax_override = _check_pax_extension(raw.read(size))
        if typeflag == b"x" and pax_override is not None:
            return pax_override
    return current_pax_size


def _require_only_trailing_zeros(raw: io.BufferedIOBase | io.BytesIO) -> None:
    while chunk := raw.read(_ZERO_CHECK_CHUNK_BYTES):
        if any(chunk):
            raise _refused(_Refusal.ARCHIVE)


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


def _check_pax_extension(payload: bytes) -> int | None:
    """Reject PAX sparse attributes and negative sizes; return any explicit `size` override."""
    override: int | None = None
    position = 0
    total = len(payload)
    while position < total:
        space = payload.find(b" ", position)
        if space <= position:
            raise _refused(_Refusal.ARCHIVE)
        length_bytes = payload[position:space]
        if not length_bytes.isdigit():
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
        if key == b"size":
            if not value.isdigit():
                raise _refused(_Refusal.ARCHIVE)
            override = int(value)
        position = end
    return override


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
    description: CommitDescription,
) -> GitObjectId | None:
    """Stream each file of an uncompressed tar on disk straight into Git blobs, then commit
    them on `main` with origin `api`. `None` if `main` holds these files already."""
    archive_size = archive_path.stat().st_size
    with archive_path.open("rb") as raw:
        _scan_tar_stream(raw, archive_size)
    placed: dict[str, PlaceSourceBlob] = {}
    dir_prefixes: set[str] = set()
    try:
        with tarfile.open(archive_path, mode="r|") as archive:
            for member in archive:
                if member.isdir():
                    continue
                name, path = _checked_member(
                    member, seen=placed, dir_prefixes=dir_prefixes, archive_size=archive_size
                )
                content: object = archive.extractfile(member)
                if not isinstance(content, io.IOBase):
                    raise _refused(_Refusal.MEMBER_KIND)
                with content:
                    blob = store.store_blob_stream(content, size=member.size)
                placed[name] = PlaceSourceBlob(path, blob)
    except tarfile.TarError as error:
        raise _refused(_Refusal.ARCHIVE) from error
    if not placed:
        raise _refused(_Refusal.EMPTY)
    changes = tuple(placed[name] for name in sorted(placed))
    return _publish_changes(store, main, changes, description)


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
    EMPTY = "An upload holds at least one file."


def _refused(reason: _Refusal) -> DmwError:
    details: dict[str, JsonValue] = {"field": "upload", "rule": reason.name.lower()}
    if reason is _Refusal.FILE_COUNT:
        details["limit"] = MAXIMUM_UPLOADED_FILES
    return DmwError(ErrorCode.INVALID_VALUE, reason.value, details=details)
