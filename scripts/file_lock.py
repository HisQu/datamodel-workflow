"""The system's lock on a file's first byte, which it drops with its process: one holder at a time
across processes. `just wt` (worktree_lock.py) and deploy retention (deploy_retention_run.py) hold
it. Standard library only."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

if TYPE_CHECKING:
    from typing import BinaryIO


def locked(handle: BinaryIO, *, lock: bool) -> bool:
    """Take or drop the lock on the file's first byte; False when another holds it."""
    try:
        if sys.platform == "win32":
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK if lock else msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(handle.fileno(), (fcntl.LOCK_EX | fcntl.LOCK_NB) if lock else fcntl.LOCK_UN)
    except OSError:
        return False
    return True
