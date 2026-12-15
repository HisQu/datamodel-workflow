"""One `just wt` command at a time, across processes (scripts/worktrees.py, Sol r1 S2): the
system's lock on a file's first byte, which it drops with its process, so a `purging` mark found
while holding the lock is a purge that stopped, never one still running."""

from __future__ import annotations

import contextlib
import time
from typing import TYPE_CHECKING

from file_lock import locked
from worktree_guards import Refused

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


@contextlib.contextmanager
def acting(lock: Path, *, wait_seconds: float) -> Iterator[None]:
    """Hold the lock from the first guard to the last removal; wait for another holder up to
    `wait_seconds`, then refuse."""
    lock.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + wait_seconds
    with lock.open("a+b") as handle:
        while not locked(handle, lock=True):
            if time.monotonic() >= deadline:
                message = f"another `just wt` command holds {lock}; run this one once it ends"
                raise Refused(message)
            time.sleep(1)
        try:
            yield
        finally:
            locked(handle, lock=False)
