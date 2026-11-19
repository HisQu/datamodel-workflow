"""`just wt` runs this as origin/v2 has it (the justfile's `wt` recipes), so the worktree tool that
runs is origin/v2's, whatever scripts the checkout `just` runs in holds. On 19 Nov a `wt new` from
the shared docs checkout ran its copy of 7 Nov, which did its housekeeping in the caller and did
not return. origin/v2's `scripts/`, of one commit, is taken once per version into a folder of the
system's temp folder, which the housekeeping it starts runs from too. Choosing, taking and
touching a version and removing those unused for a day happen under one lock, so no launch removes
a version another has just chosen; nothing that runs from one lives a day. Offline it runs the
origin/v2 last fetched. Standard library only: it runs before any of our scripts is on disk."""

from __future__ import annotations

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, BinaryIO

if TYPE_CHECKING:
    from collections.abc import Iterator

UNUSED_SECONDS = 24 * 3600


def git(*arguments: str) -> bytes:
    return subprocess.check_output(["git", *arguments])  # noqa: S603, S607 - fixed git argv


@contextlib.contextmanager
def held(lock: Path) -> Iterator[None]:
    """The lock on the file's first byte, waited for; worktree_lock.py can't be imported yet."""
    with lock.open("a+b") as handle:
        take(handle, lock=True)
        try:
            yield
        finally:
            take(handle, lock=False)


def take(handle: BinaryIO, *, lock: bool) -> None:
    if sys.platform == "win32":
        import msvcrt  # noqa: PLC0415 - per platform

        handle.seek(0)
        while True:
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK if lock else msvcrt.LK_UNLCK, 1)
            except OSError:
                if not lock:
                    raise
                time.sleep(0.1)
            else:
                return
    else:
        import fcntl  # noqa: PLC0415 - per platform

        fcntl.flock(handle.fileno(), fcntl.LOCK_EX if lock else fcntl.LOCK_UN)


def tool() -> Path:
    """The scripts folder of origin/v2's commit now, taken into the temp folder under its tree's
    name if it isn't there; those unused for a day are removed."""
    commit = git("rev-parse", "--verify", "origin/v2^{commit}").decode().strip()
    versions = Path(tempfile.gettempdir()) / "dmw-wt-tool"
    versions.mkdir(exist_ok=True)
    home = versions / git("rev-parse", f"{commit}:scripts").decode().strip()
    with held(versions / ".lock"):
        if not (home / "scripts" / "worktrees.py").is_file():
            draft = Path(tempfile.mkdtemp(dir=versions, prefix=".draft-"))
            with tarfile.open(fileobj=io.BytesIO(git("archive", commit, "scripts"))) as archive:
                archive.extractall(draft, filter="data")
            draft.rename(home)
        os.utime(home)  # chosen: kept another day
        for other in versions.iterdir():
            old = other.stat().st_mtime < time.time() - UNUSED_SECONDS
            if other != home and old and not other.name.startswith(".lock"):
                shutil.rmtree(other, ignore_errors=True)
    return home / "scripts"


def main() -> int:
    checkout = git("rev-parse", "--show-toplevel").decode().strip()
    environment = {**os.environ, "DMW_WT_REPOSITORY": checkout}
    worktrees = str(tool() / "worktrees.py")
    return subprocess.call([sys.executable, worktrees, *sys.argv[1:]], env=environment)  # noqa: S603


if __name__ == "__main__":  # also as the `wt` recipe runs it, with `exec`
    sys.exit(main())
