"""The installation's data volume and the free space it keeps (`content.hosting.
minimum_free_disk_bytes`): the one reading of free space, the one floor and the one count of
bytes promised to writes. Module A asks it before a new account or project, module B before
an upload, an import or a fetch writes, and while one fetches (PRV-186).

It reads the disk when asked, with no timer of its own: one `statvfs` (`GetDiskFreeSpaceEx` on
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
    """Less what is promised to writes that are not on the disk yet (`DataVolume.claim`)."""
    minimum_free_bytes: int

    @property
    def room_bytes(self) -> int:
        """What may still be written above the floor; negative below it."""
        return self.free_bytes - self.minimum_free_bytes

    @property
    def low(self) -> bool:
        """Below its floor: the installation takes on nothing that grows its storage."""
        return self.room_bytes < 0


class StorageLowError(DmwError):
    """`storage_low`: no number in it, as only whoever manages the installation reads the floor
    and the free space. `room_bytes` is for the server alone: the room there was."""

    def __init__(self, room_bytes: int) -> None:
        super().__init__(
            ErrorCode.STORAGE_LOW,
            "The server is low on disk space and takes nothing new for now. Ask an administrator.",
            details={"setting": FREE_DISK_FLOOR_SETTING},
        )
        self.room_bytes = room_bytes


@final
class DataVolume:
    """One per server, so writes at once see each other's promises: a body being received, a
    commit being written. Claims run on its event loop, with no wait between check and
    count."""

    __slots__ = ("_directory", "_minimum_free_bytes", "_promised")

    def __init__(self, directory: Path, minimum_free_bytes: int) -> None:
        self._directory = directory
        self._minimum_free_bytes = minimum_free_bytes
        self._promised = 0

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
            free_bytes=shutil.disk_usage(_existing(self._directory)).free - self._promised,
            minimum_free_bytes=self._minimum_free_bytes,
        )

    def require_room(self, amount: int = 0) -> None:
        """Raise `storage_low` unless `amount` more bytes, besides what is promised, leave the
        floor free; nothing is promised."""
        if (room := self.read().room_bytes) < amount:
            raise StorageLowError(room)

    def claim(self, amount: int) -> None:
        """Promise `amount` bytes to a write, or raise `storage_low`; `release` ends it."""
        self.require_room(amount)
        self._promised += amount

    def release(self, amount: int) -> None:
        self._promised = max(0, self._promised - amount)


def _existing(directory: Path) -> Path:
    """The nearest folder that exists: the data folder may not be made yet."""
    while not directory.exists() and directory.parent != directory:
        directory = directory.parent
    return directory
