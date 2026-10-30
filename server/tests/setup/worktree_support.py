"""Shared by the `just wt` tests (BV-11): git on fictional repositories, a package made
through `new`, a commit, a link, and a retire stopped part way. The `worktrees` and `shared`
fixtures are in this folder's conftest.py."""

from __future__ import annotations

import datetime
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

EXPIRES = datetime.date(2026, 11, 4)


def git(folder: Path, *arguments: str) -> str:
    return subprocess.run(  # noqa: S603 - fixed git argv on a fictional repository
        ["git", "-C", str(folder), *arguments],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def made(worktrees: ModuleType, shared: Path, package: str = "pkg") -> Path:
    worktrees.new(shared, package, "a fictional builder (thread x)", EXPIRES)
    return shared.parent / ".local" / "wt" / package


def commit(tree: Path, name: str, text: str) -> None:
    (tree / name).write_text(text, encoding="utf-8")
    git(tree, "add", name)
    git(tree, "commit", "--quiet", "-m", f"fictional {name}")


def link(target: Path, at: Path) -> None:
    """A link to `target`: a junction on Windows (as npm can leave), else a symlink."""
    if sys.platform == "win32":
        import _winapi  # noqa: PLC0415 - Windows only

        _winapi.CreateJunction(str(target), str(at))
    else:
        at.symlink_to(target)


def stopped_retire(worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A retire stopped at the owner file's rename: the tree moved, its mark at `retiring`."""
    tree = made(worktrees, shared)
    real_rename = type(tree).rename

    def owner_file_held_open(path: Path, target: Path) -> Path:
        if path.name == "pkg.owner.toml":
            message = "a file held open"
            raise PermissionError(message)
        return real_rename(path, target)

    monkeypatch.setattr(type(tree), "rename", owner_file_held_open)
    with pytest.raises(worktrees.Refused, match="finishes it"):
        worktrees.retire(shared, "pkg", act=True)
    monkeypatch.setattr(type(tree), "rename", real_rename)
    return tree


def stopped_purge(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch, *, at: str = ""
) -> Path:
    """A purge stopped at the first removal, or at the removal of the file named `at`."""
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)
    real_remove = worktrees.remove

    def held_open(path: Path) -> None:
        if not at or path.name == at:
            message = "a file held open"
            raise PermissionError(message)
        real_remove(path)

    monkeypatch.setattr(worktrees, "remove", held_open)
    worktrees.purge(shared, 0, act=True)
    monkeypatch.setattr(worktrees, "remove", real_remove)
    return shared.parent / ".local" / "wt-retired"
