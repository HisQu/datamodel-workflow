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


def read_upload_archive(body: bytes) -> tuple[UploadedFile, ...]:
    """The regular files of an uncompressed tar, by path. Folders are implied by the paths;
    links, devices, sparse files (whose size is not bounded by the body's), duplicate paths
    and an empty archive are refused (`invalid_value`)."""
    try:
        return _read_archive(body)
    except tarfile.TarError as error:
        raise _refused(_Refusal.ARCHIVE) from error


def validate_upload_archive(archive_path: Path) -> int:
    """Validate an uncompressed tar on disk without buffering file bodies in memory.
    Returns the number of regular files."""
    try:
        return _validate_archive(archive_path)
    except tarfile.TarError as error:
        raise _refused(_Refusal.ARCHIVE) from error


def _read_archive(body: bytes) -> tuple[UploadedFile, ...]:
    files: dict[str, UploadedFile] = {}
    with tarfile.open(fileobj=io.BytesIO(body), mode="r:") as archive:
        for member in archive:
            if member.isdir():
                continue
            name, path = _checked_member(member, seen=files, archive_size=len(body))
            content = archive.extractfile(member)
            if content is None:
                raise _refused(_Refusal.MEMBER_KIND)
            files[name] = (path, content.read())
    if not files:
        raise _refused(_Refusal.EMPTY)
    return tuple(files[name] for name in sorted(files))


def _validate_archive(archive_path: Path) -> int:
    archive_size = archive_path.stat().st_size
    seen: set[str] = set()
    with tarfile.open(archive_path, mode="r:") as archive:
        for member in archive:
            if member.isdir():
                continue
            name, _ = _checked_member(member, seen=seen, archive_size=archive_size)
            seen.add(name)
    if not seen:
        raise _refused(_Refusal.EMPTY)
    return len(seen)


def _checked_member(
    member: tarfile.TarInfo,
    *,
    seen: set[str] | dict[str, UploadedFile] | dict[str, PlaceSourceBlob],
    archive_size: int,
) -> tuple[str, SourceFilePath]:
    if not member.isreg() or member.issparse():
        raise _refused(_Refusal.MEMBER_KIND)
    if member.offset_data + member.size > archive_size:
        raise _refused(_Refusal.ARCHIVE)
    name = member.name.removeprefix("./")
    if name in seen:
        raise _refused(_Refusal.DUPLICATE_PATH)
    if len(seen) == MAXIMUM_UPLOADED_FILES:
        raise _refused(_Refusal.FILE_COUNT)
    return name, SourceFilePath(name)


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
    placed: dict[str, PlaceSourceBlob] = {}
    try:
        with tarfile.open(archive_path, mode="r:") as archive:
            for member in archive:
                if member.isdir():
                    continue
                name, path = _checked_member(member, seen=placed, archive_size=archive_size)
                content: object = archive.extractfile(member)
                if not isinstance(content, io.IOBase):
                    raise _refused(_Refusal.MEMBER_KIND)
                with content:
                    blob = store.store_blob_stream(content)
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
    FILE_COUNT = "An upload holds too many files."
    EMPTY = "An upload holds at least one file."


def _refused(reason: _Refusal) -> DmwError:
    details: dict[str, JsonValue] = {"field": "upload", "rule": reason.name.lower()}
    if reason is _Refusal.FILE_COUNT:
        details["limit"] = MAXIMUM_UPLOADED_FILES
    return DmwError(ErrorCode.INVALID_VALUE, reason.value, details=details)
