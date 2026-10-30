"""What a purge that stopped part way left, for a person to look at (`just wt purge --finish
<package>`'s dry run; scripts/worktrees.py), and the commands that remove it by hand when the
guards keep it. It reads; it deletes nothing."""

from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path
from typing import Final

from gate_runner.levels import INTEGRATION_REF
from worktree_guards import (
    beside_of,
    git,
    merged,
    refuse_links,
    registered_here,
    scan,
    succeeds,
    worktrees,
)

# How many of what is left the listing names one by one.
FINISH_LISTED: Final = 50


def left_behind(repository: Path, retired: Path, package: str, mark: Path, *, kept: bool) -> None:
    """What a stopped purge left, for a look, and the commands that remove it by hand when the
    guards keep it."""
    tree = retired / package
    beside = beside_of(retired, package)
    refuse_links(beside)
    contents = scan(repository, tree, beside)
    print(  # noqa: T201
        f"What is left of {package}: {len(contents.files)} files, {contents.size / 2**30:.2f} GiB."
    )
    for file in contents.files[:FINISH_LISTED]:
        print(f"  {Path(file).relative_to(retired)}")  # noqa: T201
    if len(contents.files) > FINISH_LISTED:
        print(f"  ... and {len(contents.files) - FINISH_LISTED} more files")  # noqa: T201
    for hazard in contents.found:
        print(f"Look before deleting, {hazard}")  # noqa: T201
    registered = tree in worktrees(repository)
    if registered and registered_here(repository, tree) and not contents.found:
        status = git(tree, "status", "--porcelain=v1", "--untracked-files=all")
        print("git status of the tree (staged, changed and untracked files):")  # noqa: T201
        print("\n".join(f"  {line}" for line in status.splitlines()) or "  clean")  # noqa: T201
    elif registered:
        # Git in the tree would read through whatever its `.git` names (4b Sol r6 R6-1).
        print("git status of the tree: not read, its `.git` isn't safely this worktree's own")  # noqa: T201
    branch = f"refs/heads/wt/{package}"
    has_branch = succeeds(repository, "rev-parse", "--verify", "--quiet", branch)
    if has_branch:
        landed = merged(repository, branch)
        print(  # noqa: T201
            f"Branch wt/{package}: {'merged into' if landed else 'has changes'} {INTEGRATION_REF}"
        )
    if not kept:
        print(f"Dry run: `just wt purge --finish {package} --yes` finishes it.")  # noqa: T201
        return
    print("The guards keep it; to remove it by hand, after that look:")  # noqa: T201
    for path in (tree, *beside):
        if os.path.lexists(path):
            print(f"  {removal_command(path)}")  # noqa: T201
    git_c = f"git -C {quoted(str(repository))}"
    if registered:
        print(f"  {git_c} worktree remove --force {quoted(str(tree))}")  # noqa: T201
    if has_branch:
        print(f"  {git_c} branch -D wt/{package}")  # noqa: T201
    print(f"  {removal_command(mark)}")  # noqa: T201


def quoted(text: str) -> str:
    """One argument for the shell a person here types into: PowerShell on Windows, else sh."""
    if sys.platform == "win32":
        argument = "'" + text.replace("'", "''") + "'"
    else:
        argument = shlex.quote(text)
    return argument


def removal_command(path: Path) -> str:
    """The command a person runs to remove one path, long paths included on Windows."""
    if sys.platform == "win32":
        command = f"Remove-Item -LiteralPath {quoted('\\\\?\\' + str(path))} -Recurse -Force"
    else:
        command = f"rm -rf -- {quoted(str(path))}"
    return command
