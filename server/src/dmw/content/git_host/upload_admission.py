"""Admitting a local folder upload to the repositories' disk (content.md D-18): the settings
that bound one upload, and the free space the disk keeps while uploads are received and
published at once. The HTTP layer stages within them; `uploads` checks the archive's shape.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.git_host.uploads import UploadManifest
    from dmw.kernel.config import HostingSettings
    from dmw.kernel.data_volume import DataVolume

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
            maximum_folders=hosting.maximum_upload_folders,
            maximum_path_segments=hosting.maximum_upload_path_segments,
        )


class DiskHeadroom:
    """The repositories' disk (`DataVolume`), on which upload bodies are staged too, and the
    bytes promised to upload writes that are not on it yet: a body being received, a commit
    being written. A promise that would leave less than the volume's floor free is refused
    (`storage_low`): the server is shared. One per server, so uploads at once see each
    other's promises; claims run on its event loop, with no await between check and count."""

    __slots__ = ("_promised", "_volume")

    def __init__(self, volume: DataVolume) -> None:
        self._volume = volume
        self._promised = 0

    @property
    def directory(self) -> Path:
        return self._volume.directory

    def require_room(self, amount: int = 0) -> None:
        """Raise `storage_low` unless `amount` more bytes, besides what is promised, leave the
        floor free; nothing is promised."""
        self._volume.require_room(self._promised + amount)

    def claim(self, amount: int) -> None:
        self._volume.require_room(self._promised + amount)
        self._promised += amount

    def release(self, amount: int) -> None:
        self._promised = max(0, self._promised - amount)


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
