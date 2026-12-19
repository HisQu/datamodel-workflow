"""Admitting a local folder upload to the repositories' disk (content.md D-18): the settings
that bound one upload, and the free space the disk keeps while uploads are received and
published at once. The HTTP layer stages within them; `uploads` checks the archive's shape.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.git_host.uploads import UploadManifest
    from dmw.kernel.config import HostingSettings

_ALLOCATION_PER_FILE: Final = 8192
"""A file's loose object, rounded up to file-system blocks, and its tree entry."""
_ALLOCATION_PER_FOLDER: Final = 8192
"""A folder's tree object, rounded up to file-system blocks, and its entry in its parent."""
_REPOSITORY_SETUP: Final = 1024 * 1024
"""A first upload's new repository, the commit, its ref and its log entries."""


@dataclass(frozen=True, slots=True)
class UploadLimits:
    """What bounds one local folder upload: the `content.hosting` settings of the same names
    (configuration_defaults.toml). The HTTP layer stages within the first five; `uploads`
    checks the archive's shape and `DiskHeadroom` the disk, before any blob is written."""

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

    @classmethod
    def of(cls, hosting: HostingSettings) -> UploadLimits:
        """The limits the `content.hosting` settings name."""
        return cls(
            maximum_bytes=hosting.maximum_upload_bytes,
            staging_bytes=hosting.upload_staging_bytes,
            maximum_active=hosting.maximum_active_uploads,
            receive_deadline_seconds=hosting.upload_receive_deadline_seconds,
            minimum_free_disk_bytes=hosting.minimum_free_disk_bytes,
            maximum_folders=hosting.maximum_upload_folders,
            maximum_path_segments=hosting.maximum_upload_path_segments,
        )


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
    well under 1 % to incompressible data), a tree for every folder its paths imply, and the
    repository a first upload creates."""
    content = sum(entry.size for entry in manifest.entries)
    return (
        content
        + content // 100
        + len(manifest.entries) * _ALLOCATION_PER_FILE
        + manifest.folder_count * _ALLOCATION_PER_FOLDER
        + _REPOSITORY_SETUP
    )
