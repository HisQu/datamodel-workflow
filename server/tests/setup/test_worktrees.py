"""`just wt` (scripts/worktrees.py, BV-11): a package worktree is made from origin/v2 with its owner
file, and retired only when nothing in it can be lost; every guard fails closed on a real case."""

from __future__ import annotations

import datetime
import importlib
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


@pytest.fixture
def worktrees() -> ModuleType:
    return importlib.import_module("worktrees")


@pytest.fixture
def shared(tmp_path: Path) -> Path:
    """A fictional shared checkout on branch v2, `origin/v2` at its tip, `.local/wt` beside it."""
    checkout = tmp_path / "dmw" / "v2"
    checkout.mkdir(parents=True)
    git(checkout, "init", "--quiet", "--initial-branch", "v2")
    git(checkout, "config", "user.email", "ada@example.org")
    git(checkout, "config", "user.name", "Ada Fictional")
    (checkout / ".gitignore").write_text("node_modules/\n.local/\n", encoding="utf-8")
    (checkout / "notes.txt").write_text("fictional\n", encoding="utf-8")
    git(checkout, "add", ".")
    git(checkout, "commit", "--quiet", "-m", "start")
    git(checkout, "update-ref", "refs/remotes/origin/v2", "HEAD")
    return checkout


def made(worktrees: ModuleType, shared: Path, package: str = "pkg") -> Path:
    worktrees.new(shared, package, "a fictional builder (thread x)", EXPIRES)
    return shared.parent / ".local" / "wt" / package


# Spec: BV-11: `new` makes the tree on wt/<package> from origin/v2 with its owner file and
# refuses a package that exists.
def test_new_makes_the_tree_from_origin_v2_with_its_owner_file(
    worktrees: ModuleType, shared: Path
) -> None:
    tree = made(worktrees, shared)

    assert git(tree, "rev-parse", "--abbrev-ref", "HEAD").strip() == "wt/pkg"
    assert git(tree, "rev-parse", "HEAD") == git(shared, "rev-parse", "origin/v2")
    owner = (tree.parent / "pkg.owner.toml").read_text(encoding="utf-8")
    assert 'owner = "a fictional builder (thread x)"' in owner
    assert 'expires = "2026-11-04"' in owner
    assert not (tree / "node_modules").exists()
    with pytest.raises(worktrees.Refused, match="exists already"):
        made(worktrees, shared)


def reparse_point(tree: Path) -> None:
    """A link out of the tree inside an ignored build folder, where npm leaves its links, so
    only the reparse-point guard can see it: a junction on Windows, else a symlink."""
    target, link = tree.parent / "elsewhere", tree / "node_modules" / "linked"
    target.mkdir()
    link.parent.mkdir()
    if sys.platform == "win32":
        import _winapi  # noqa: PLC0415 - Windows only

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target)


# Spec: BV-11's risk: each guard fails closed on a real case and removes nothing, even with --yes.
@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("unmerged", "adds changes"),
        ("changed", "changes, untracked"),
        ("untracked", "changes, untracked"),
        ("ignored outside build folders", "changes, untracked"),
        ("reparse point", "reparse points"),
    ],
)
def test_retire_refuses_whatever_could_be_lost_and_removes_nothing(
    worktrees: ModuleType, shared: Path, case: str, reason: str
) -> None:
    tree = made(worktrees, shared)
    if case == "unmerged":
        (tree / "work.txt").write_text("unpushed\n", encoding="utf-8")
        git(tree, "add", "work.txt")
        git(tree, "commit", "--quiet", "-m", "unpushed work")
    elif case == "changed":
        (tree / "notes.txt").write_text("edited\n", encoding="utf-8")
    elif case == "untracked":
        (tree / "draft.txt").write_text("draft\n", encoding="utf-8")
    elif case == "ignored outside build folders":
        (tree / ".local").mkdir()
        (tree / ".local" / "result.txt").write_text("evidence\n", encoding="utf-8")
    else:
        reparse_point(tree)

    with pytest.raises(worktrees.Refused, match=reason):
        worktrees.retire(shared, "pkg", act=True)

    assert tree.is_dir()
    assert (tree.parent / "pkg.owner.toml").is_file()
    assert "wt/pkg" in git(shared, "branch", "--list", "wt/pkg")


# Spec: BV-11: merged by content (a squash on origin/v2 counts, as `git merge-tree` decides);
# a dry run removes nothing; --yes removes the tree with its build folders and read-only files,
# what sits beside it, the registration and the branch.
def test_retire_removes_a_tree_merged_by_content_only_with_yes(
    worktrees: ModuleType, shared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tree = made(worktrees, shared)
    (tree / "work.txt").write_text("landed\n", encoding="utf-8")
    git(tree, "add", "work.txt")
    git(tree, "commit", "--quiet", "-m", "work")
    (shared / "work.txt").write_text("landed\n", encoding="utf-8")
    git(shared, "add", "work.txt")
    git(shared, "commit", "--quiet", "-m", "the same work, squashed")
    git(shared, "update-ref", "refs/remotes/origin/v2", "HEAD")
    installed = tree / "frontend" / "node_modules" / "left-pad"
    installed.mkdir(parents=True)
    (installed / "index.js").write_text("fictional\n", encoding="utf-8")
    (installed / "index.js").chmod(0o444)
    (tree.parent / "pkg.logs").mkdir()
    (tree.parent / "pkg.logs" / "run.log").write_text("fictional\n", encoding="utf-8")

    worktrees.retire(shared, "pkg", act=False)
    assert "Would remove" in capsys.readouterr().out
    assert installed.is_dir()

    worktrees.retire(shared, "pkg", act=True)
    assert not tree.exists()
    assert not (tree.parent / "pkg.logs").exists()
    assert not (tree.parent / "pkg.owner.toml").exists()
    assert git(shared, "branch", "--list", "wt/pkg") == ""
    assert str(tree) not in git(shared, "worktree", "list")


# Spec: BV-11: `list --stale` names what a checkup should retire, and reads another agent's
# owner file it can't parse as a note, not a failure.
def test_list_stale_names_merged_expired_and_unreadable_owner_files(
    worktrees: ModuleType, shared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made(worktrees, shared, "merged-one")
    expired = made(worktrees, shared, "expired-one")
    (expired / "work.txt").write_text("unpushed\n", encoding="utf-8")
    git(expired, "add", "work.txt")
    git(expired, "commit", "--quiet", "-m", "unpushed work")
    (expired.parent / "expired-one.owner.toml").write_text(
        'expires = "when it is pushed, or 2026-10-01"\n', encoding="utf-8"
    )
    unreadable = made(worktrees, shared, "unreadable-one")
    (unreadable / "work.txt").write_text("unpushed\n", encoding="utf-8")
    git(unreadable, "add", "work.txt")
    git(unreadable, "commit", "--quiet", "-m", "unpushed work")
    (unreadable.parent / "unreadable-one.owner.toml").write_text(
        'owner = "C:\\Users"\n', encoding="utf-8"
    )

    worktrees.listing(shared, stale_only=True)

    lines = capsys.readouterr().out.splitlines()
    assert "merged-one: merged (expires 2026-11-04)" in lines
    assert "expired-one: expired (expires 2026-10-01)" in lines
    assert any(line.startswith("unreadable-one: unreadable owner file") for line in lines)
