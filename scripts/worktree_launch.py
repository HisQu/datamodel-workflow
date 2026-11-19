"""`just wt` runs this as origin/v2 has it (the justfile's `wt` recipes), so the worktree tool that
runs is origin/v2's, whatever scripts the checkout `just` runs in holds. On 19 Nov a `wt new` from
the shared docs checkout ran its copy of 7 Nov, which did its housekeeping in the caller and did
not return. origin/v2's `scripts/` is taken once per version into a folder of the system's temp
folder, which the housekeeping it starts runs from too; a version unused for a day is removed.
Offline it runs the origin/v2 last fetched. Standard library only: it runs before anything else."""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

UNUSED_SECONDS = 24 * 3600


def git(*arguments: str) -> bytes:
    return subprocess.check_output(["git", *arguments])  # noqa: S603, S607 - fixed git argv


def tool() -> Path:
    """origin/v2's scripts folder, taken once into the temp folder under its tree's name."""
    versions = Path(tempfile.gettempdir()) / "dmw-wt-tool"
    home = versions / git("rev-parse", "origin/v2:scripts").decode().strip()
    if not (home / "scripts" / "worktrees.py").is_file():
        versions.mkdir(exist_ok=True)
        draft = Path(tempfile.mkdtemp(dir=versions, prefix=".draft-"))
        with tarfile.open(fileobj=io.BytesIO(git("archive", "origin/v2", "scripts"))) as archive:
            archive.extractall(draft, filter="data")
        try:
            draft.rename(home)
        except OSError:  # another `just wt` took this version first
            shutil.rmtree(draft, ignore_errors=True)
    os.utime(home)  # in use: kept another day
    for other in versions.iterdir():
        if other != home and other.stat().st_mtime < time.time() - UNUSED_SECONDS:
            shutil.rmtree(other, ignore_errors=True)
    return home / "scripts"


def main() -> int:
    checkout = git("rev-parse", "--show-toplevel").decode().strip()
    environment = {**os.environ, "DMW_WT_REPOSITORY": checkout}
    worktrees = str(tool() / "worktrees.py")
    return subprocess.call([sys.executable, worktrees, *sys.argv[1:]], env=environment)  # noqa: S603


if __name__ == "__main__":  # also as the `wt` recipe runs it, with `exec`
    sys.exit(main())
