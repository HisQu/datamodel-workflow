"""Shared by the `just wt` tests (BV-11): git on fictional repositories, a package made
through `new`, a commit, a link, a retire stopped part way, and a fake Lords. The `worktrees` and
`shared` fixtures are in this folder's conftest.py."""

from __future__ import annotations

import datetime
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType

EXPIRES = datetime.datetime.now(tz=datetime.UTC).date() + datetime.timedelta(days=30)
"""A package's expiry, a month after today as the tool reads it (UTC): a fixed date ran out on
5 Nov 2026 and turned merged packages into expired ones, which `new` then retired."""


@dataclass
class FakeLords:
    """`lords uninstall --place <tree> --json` (worktree_lords.py): it answers `code` with its
    `planned` (path in the tree, action), `remaining` and `error`, as Lords' JSON has them, and with
    --apply takes the planned `remove` paths away; `meanwhile` is a file someone else writes into
    the tree while it does. It keeps each call's arguments, the place as a path, and whether the
    tree was there when Lords was asked."""

    code: int = 0
    planned: tuple[tuple[str, str], ...] = ()
    remaining: tuple[str, ...] = ()
    error: str | None = None
    meanwhile: str | None = None
    calls: list[list[str | Path]] = field(default_factory=list)
    tree_there: list[bool] = field(default_factory=list)

    def __call__(self, command: list[str], **_options: object) -> subprocess.CompletedProcess[str]:
        tree = Path(command[command.index("--place") + 1])
        self.calls.append([Path(part) if part == str(tree) else part for part in command[1:]])
        self.tree_there.append(tree.is_dir())
        for path, action in self.planned if "--apply" in command else ():
            if action == "remove" and (tree / path).is_dir():
                shutil.rmtree(tree / path)
            elif action == "remove":
                (tree / path).unlink()
        if self.meanwhile is not None and "--apply" in command:
            (tree / self.meanwhile).write_text("written meanwhile\n", encoding="utf-8")
        answer = {
            "format": 1,
            "exit": self.code,
            "error": self.error,
            "planned": [{"path": str(tree / p), "action": a, "note": "-"} for p, a in self.planned],
            "remaining": [{"path": str(tree / p), "note": "changed"} for p in self.remaining],
        }
        text = json.dumps(answer)  # noqa: TID251 - Lords' wire form
        return subprocess.CompletedProcess(command, self.code, text, "")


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


def expire(shared: Path, package: str) -> None:
    """The package's owner file with a date that has passed."""
    owner_file = shared.parent / ".local" / "wt" / f"{package}.owner.toml"
    owner_file.write_text('owner = "a fictional builder"\nexpires = "2026-10-01"\n', "utf-8")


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
