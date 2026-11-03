"""The versions of its items a project seed has ever shipped (F158 part 2c).

A load of a seed with a history replaces an item whose content differs from the seed's
(`ExistingItemPolicy.REPLACE_CHANGED`). That is right for a version an earlier load wrote, and
wrong for one a person made on the server since: their edit would be overwritten. The seed's
own versions are the blobs of its item files now, those its history recorded, and every earlier
blob of its item files in the Git history of the checkout the loader runs from: a load (D-7
included) runs from a checkout of the seed's repository. Outside one, only the first two are
known, and a load keeps every item the server holds at another version.
"""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

from dmw.seeding.process_seed import git_blob_id

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.seeding.process_seed import ProcessSeed

_GIT_TIMEOUT_SECONDS = 60


def shipped_versions(seed: ProcessSeed) -> frozenset[str]:
    """Blob IDs of every version of the seed's item files it has ever shipped."""
    current = {item.blob for item in seed.items}
    recorded = {
        git_blob_id(item.file.encode())
        for history in seed.history
        for change_set in history.change_sets
        for items in (change_set.items, *(revision.items for revision in change_set.revisions))
        for item in items
        if item.file is not None
    }
    earlier = set() if seed.directory is None else _blobs_in_git(seed.directory)
    return frozenset(current | recorded | earlier)


def _blobs_in_git(directory: Path) -> set[str]:
    """Every blob a file under `directory` has had in the checkout's history; none outside a
    checkout or when Git cannot say."""
    log = _git(directory, "log", "--format=%x00%H", "--name-only", "--no-renames", "--", ".")
    if log is None:
        return set()
    wanted: list[str] = []
    commit = ""
    for line in log.splitlines():
        if line.startswith("\0"):
            commit = line[1:]
        elif line and commit:
            wanted.append(f"{commit}:{line}")
    if not wanted:
        return set()
    checked = _git(directory, "cat-file", "--batch-check", stdin="\n".join(wanted) + "\n")
    if checked is None:
        return set()
    return {
        fields[0]
        for line in checked.splitlines()
        if len(fields := line.split()) == 3 and fields[1] == "blob"
    }


def _git(directory: Path, *arguments: str, stdin: str | None = None) -> str | None:
    """Git's output (paths are from the repository root, as `cat-file` reads them); `None`
    if Git refuses or is absent."""
    try:
        done = subprocess.run(  # noqa: S603 - a fixed Git command on the seed folder
            ["git", "-c", "core.quotePath=false", *arguments],  # noqa: S607 - Git from PATH
            cwd=directory,
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None
