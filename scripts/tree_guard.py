# ruff: noqa: T201
"""A check run counts only for the tree it ran on: `run -- <command>` records HEAD and the
working tree before the command and again after it, and fails the run if either moved.

The working tree is hashed as Git would commit it, untracked files included and ignored ones
left out, through a copy of the index without its flags (assume-unchanged, skip-worktree), so
none can hide a file and a tracked file stays tracked; the real index is never written. A second
edit to a file that was already changed counts too, which `git status` alone would miss.
`just check-leaves` and `just verify` run under it (Johannes, 28 Oct: three runs today described
no single tree). Standard library only."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]
GIT_TIMEOUT_SECONDS: Final = 120


@dataclass(frozen=True, slots=True)
class TreeState:
    head: str
    tree: str
    """The working tree's hash, as `git write-tree` gives it for everything `git add -A` takes."""


def _git(
    directory: Path,
    *arguments: str,
    environment: dict[str, str] | None = None,
    stdin: str = "",
) -> str:
    completed = subprocess.run(  # noqa: S603 - argv built here, no shell
        ["git", *arguments],  # noqa: S607 - git from PATH, as every script here
        cwd=directory,
        env=environment,
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=GIT_TIMEOUT_SECONDS,
        check=True,
    )
    return completed.stdout.strip()


def tree_state(directory: Path) -> TreeState:
    index = Path(directory, _git(directory, "rev-parse", "--git-path", "index"))
    with tempfile.TemporaryDirectory(prefix="dmw-tree-guard-") as scratch:
        copy = Path(scratch, "index")
        # The copy keeps every tracked path, also one an ignore rule matches; its flags go.
        if index.is_file():
            shutil.copy2(index, copy)
        environment = {**os.environ, "GIT_INDEX_FILE": str(copy)}
        entries = _git(directory, "ls-files", "-v", "-z", environment=environment).split("\0")
        # `ls-files -v`: a lower-case tag is assume-unchanged, `S` skip-worktree.
        flagged = [entry[2:] for entry in entries if entry[:1].islower() or entry[:1] == "S"]
        if flagged:
            clear = ["update-index", "-z", "--no-assume-unchanged", "--no-skip-worktree", "--stdin"]
            _git(directory, *clear, environment=environment, stdin="\0".join(flagged))
        _git(directory, "add", "--all", environment=environment)
        tree = _git(directory, "write-tree", environment=environment)
    return TreeState(head=_git(directory, "rev-parse", "HEAD"), tree=tree)


def changes(directory: Path, before: TreeState, after: TreeState) -> list[str]:
    """What moved between two states: a moved HEAD, then the changed paths, from the commits
    and from the working tree; empty if nothing did."""
    paths: set[str] = set()
    for old, new in ((before.head, after.head), (before.tree, after.tree)):
        if old != new:
            paths.update(_git(directory, "diff-tree", "-r", "--name-only", old, new).splitlines())
    moved = [] if before.head == after.head else [f"HEAD {before.head[:12]} -> {after.head[:12]}"]
    return moved + sorted(paths)


def run_guarded(directory: Path, command: list[str]) -> int:
    """The command's exit code, or 1 if it passed on a tree that changed under it."""
    before = tree_state(directory)
    code = subprocess.run(command, cwd=directory, check=False).returncode  # noqa: S603
    moved = changes(directory, before, tree_state(directory))
    if not moved:
        return code
    print("\nThe tree changed during this run; its result doesn't count. Changed:", flush=True)
    for line in moved:
        print(f"  {line}", flush=True)
    return code or 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("run", help="run a command and fail it if the tree moved")
    run.add_argument("command", nargs=argparse.REMAINDER, help="-- then the command")
    arguments = parser.parse_args()
    command = arguments.command[1:] if arguments.command[:1] == ["--"] else arguments.command
    if not command:
        parser.error("run needs a command after --")
    return run_guarded(ROOT, command)


if __name__ == "__main__":
    sys.exit(main())
