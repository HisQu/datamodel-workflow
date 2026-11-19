"""One `just wt` command at a time, across processes (scripts/worktrees.py, Sol r1 S2): the
system's lock on a file's first byte, which it drops with its process, so a `purging` mark found
while holding the lock is a purge that stopped, never one still running; and a process of its own
for what nobody should wait on."""

from __future__ import annotations

import contextlib
import subprocess
import sys
import time
from typing import TYPE_CHECKING, BinaryIO

from worktree_guards import Refused

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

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


def detached(argv: list[str], cwd: Path) -> int:
    """Start `argv` in a process of its own, without console or window, its output nowhere, and
    return its id. It outlives its caller: on Windows outside the caller's job object where the job
    allows it (an agent's shell command ending ends its job), else in the job, ended with it at
    worst, which a stopped retire or purge survives by its mark."""

    def started(flags: int = 0, *, session: bool = False) -> int:
        return subprocess.Popen(  # noqa: S603 - our own script
            argv,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            start_new_session=session,
        ).pid

    if sys.platform == "win32":
        # A console without a window, which git and Lords inherit: with DETACHED_PROCESS they
        # would each open a console window of their own on the desktop.
        own = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        try:
            return started(own | subprocess.CREATE_BREAKAWAY_FROM_JOB)
        except PermissionError:  # a job that allows no breakaway
            return started(own)
    else:  # each platform's branch, so mypy checks each where it runs
        return started(session=True)
