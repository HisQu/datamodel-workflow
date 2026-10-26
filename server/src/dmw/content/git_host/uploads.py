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
    ReferenceUpdate,
    SourceFilePath,
    WriteSourceFile,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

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


def _read_archive(body: bytes) -> tuple[UploadedFile, ...]:
    files: dict[str, UploadedFile] = {}
    with tarfile.open(fileobj=io.BytesIO(body), mode="r:") as archive:
        for member in archive:
            if member.isdir():
                continue
            if not member.isreg() or member.issparse():
                raise _refused(_Refusal.MEMBER_KIND)
            name = member.name.removeprefix("./")
            if name in files:
                raise _refused(_Refusal.DUPLICATE_PATH)
            if len(files) == MAXIMUM_UPLOADED_FILES:
                raise _refused(_Refusal.FILE_COUNT)
            content = archive.extractfile(member)
            if content is None:
                raise _refused(_Refusal.MEMBER_KIND)
            files[name] = (SourceFilePath(name), content.read())
    if not files:
        raise _refused(_Refusal.EMPTY)
    return tuple(files[name] for name in sorted(files))


def publish_upload(
    store: VersionStore,
    main: ReferenceName,
    files: Sequence[UploadedFile],
    description: CommitDescription,
) -> GitObjectId | None:
    """Commit exactly `files` on `main` and move it, compare-and-swap, with origin `api`.
    `None` if `main` holds these files already. Blocking; the host holds the write lock."""
    head = store.read_reference(main)
    commit = store.write_commit(
        NewCommit(
            parents=() if head is None else (head,),
            tree_base=None,
            changes=tuple(WriteSourceFile(path, content) for path, content in files),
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
