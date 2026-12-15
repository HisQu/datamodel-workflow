"""The installation's data volume and the free space it keeps (`content.hosting.
minimum_free_disk_bytes`): the one reading of free space and the one floor. Module A asks it
before a new account or project, module B before an upload or import writes.

It reads the disk when asked, never on a timer: one `statvfs` (`GetDiskFreeSpaceEx` on
Windows), microseconds, no I/O on the data itself. The floor counts what other apps on the
host need too: MongoDB's volume sits on the same Docker disk in the standard setup.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Self, final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.config import ContentSettings

FREE_DISK_FLOOR_SETTING: Final = "content.hosting.minimum_free_disk_bytes"


@dataclass(frozen=True, slots=True, kw_only=True)
class DataVolumeReading:
    free_bytes: int
    minimum_free_bytes: int

    @property
    def low(self) -> bool:
        """Below its floor: the installation takes on nothing that grows its storage."""
        return self.free_bytes < self.minimum_free_bytes


@final
class DataVolume:
    __slots__ = ("_directory", "_minimum_free_bytes")

    def __init__(self, directory: Path, minimum_free_bytes: int) -> None:
        self._directory = directory
        self._minimum_free_bytes = minimum_free_bytes

    @classmethod
    def of(cls, content: ContentSettings) -> Self:
        """The installation's: the repositories' disk, where uploads are staged, beside the
        rest of the server's data."""
        return cls(content.repositories_root_directory, content.hosting.minimum_free_disk_bytes)

    @property
    def directory(self) -> Path:
        return self._directory

    def read(self) -> DataVolumeReading:
        return DataVolumeReading(
            free_bytes=shutil.disk_usage(_existing(self._directory)).free,
            minimum_free_bytes=self._minimum_free_bytes,
        )

    def require_room(self, amount: int = 0) -> None:
        """Raise `storage_low` unless `amount` more bytes leave the floor free."""
        if self.read().free_bytes - amount < self._minimum_free_bytes:
            raise storage_low(self._minimum_free_bytes)


def storage_low(minimum_free_bytes: int) -> DmwError:
    return DmwError(
        ErrorCode.STORAGE_LOW,
        "The server is low on disk space, so it takes on no new accounts, projects or "
        "uploads for now. Reading and reviewing work as before.",
        details={"setting": FREE_DISK_FLOOR_SETTING, "limit": minimum_free_bytes},
    )


def _existing(directory: Path) -> Path:
    """The nearest folder that exists: the data folder may not be made yet."""
    while not directory.exists() and directory.parent != directory:
        directory = directory.parent
    return directory
