"""Minimal Windows-compatible subset of the POSIX ``fcntl`` API.

Haiu's workspace lock layer only needs ``flock`` plus the ``LOCK_*``
constants. Windows does not ship the stdlib ``fcntl`` module, so we provide a
small shim that maps those calls to ``msvcrt.locking``.
"""

from __future__ import annotations

import os

if os.name != "nt":  # pragma: no cover - real stdlib fcntl exists on POSIX.
    raise ImportError("This fallback fcntl shim is only intended for Windows.")

import msvcrt

LOCK_SH = 1
LOCK_EX = 2
LOCK_NB = 4
LOCK_UN = 8

_LOCK_LENGTH = 1


def _ensure_lock_byte(fd: int) -> None:
    if os.fstat(fd).st_size > 0:
        return
    os.lseek(fd, 0, os.SEEK_SET)
    os.write(fd, b"\0")


def flock(fd: int, operation: int) -> None:
    """Apply a coarse whole-file lock using one leading byte.

    Windows does not expose POSIX shared locks through ``msvcrt``, so both
    ``LOCK_SH`` and ``LOCK_EX`` map to the same exclusive byte-range lock. That
    is stricter than POSIX but good enough to keep Haiu's workspace updates
    serialized on Windows.
    """

    current_pos = os.lseek(fd, 0, os.SEEK_CUR)
    try:
        _ensure_lock_byte(fd)
        os.lseek(fd, 0, os.SEEK_SET)
        if operation & LOCK_UN:
            msvcrt.locking(fd, msvcrt.LK_UNLCK, _LOCK_LENGTH)
            return

        mode = msvcrt.LK_NBLCK if operation & LOCK_NB else msvcrt.LK_LOCK
        msvcrt.locking(fd, mode, _LOCK_LENGTH)
    finally:
        os.lseek(fd, current_pos, os.SEEK_SET)
