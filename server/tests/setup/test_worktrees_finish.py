"""`just wt purge` finishes a purge that stopped part way (Johannes, 30 Oct: "it should still do
its job without someone actually needing to do that manual step!"), under the guards purge runs,
with only the tracked files it removed let pass; `--finish <package>` lists what is left as its
dry run. Each earlier review's way to fool a resume is a case the guards keep."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import EXPIRES, commit, git, link, made, stopped_purge

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path
    from types import ModuleType


def finished_by_purge(worktrees: ModuleType, shared: Path) -> None:
    worktrees.purge(shared, worktrees.RETENTION_DAYS, act=True)


def finished_by_finish(worktrees: ModuleType, shared: Path) -> None:
    worktrees.finish(shared, "pkg", act=True)


# Spec: a purge removes what sits beside, then what git ignores, then the tracked files, git's
# rules last (Sol r1 S1: a stop leaves only tracked files missing); its mark stays at `purging`;
# `--finish` lists what is left and says the guards hold; the next purge, or `--finish --yes`,
# removes the rest with the branch and the registration, whatever its date.
@pytest.mark.parametrize("finisher", [finished_by_purge, finished_by_finish])
def test_a_purge_that_stops_part_way_is_finished_by_the_next(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    finisher: Callable[[ModuleType, Path], None],
) -> None:
    tree = made(worktrees, shared)
    (tree / "node_modules").mkdir()
    (tree / "node_modules" / "fictional.js").write_text("fictional\n", encoding="utf-8")
    worktrees.retire(shared, "pkg", act=True)
    retired = shared.parent / ".local" / "wt-retired"
    real_remove = worktrees.remove
    removed: list[str] = []

    def rules_held_open(path: Path) -> None:
        if path.name == ".gitignore":
            message = "a file held open"
            raise PermissionError(message)
        removed.append(path.name)
        real_remove(path)

    monkeypatch.setattr(worktrees, "remove", rules_held_open)
    worktrees.purge(shared, 0, act=True)
    assert "the next purge finishes it" in capsys.readouterr().out
    assert removed == ["pkg.owner.toml", "node_modules", "notes.txt"]
    assert (retired / "pkg.retired").read_text(encoding="utf-8").startswith("purging ")
    monkeypatch.setattr(worktrees, "remove", real_remove)

    worktrees.finish(shared, "pkg", act=False)
    out = capsys.readouterr().out
    assert "pkg: would finish its stopped purge" in out
    assert "What is left of pkg" in out
    assert "--finish pkg --yes` finishes it" in out
    assert (retired / "pkg").is_dir()

    finisher(worktrees, shared)
    assert "pkg: finished its stopped purge" in capsys.readouterr().out
    assert not os.path.lexists(retired / "pkg")
    assert not os.path.lexists(retired / "pkg.retired")
    assert git(shared, "branch", "--list", "wt/pkg") == ""
    assert "wt/pkg" not in git(shared, "worktree", "list", "--porcelain")


def added(tree: Path) -> Path:
    (tree / "new-only-copy.txt").write_text("only here\n", encoding="utf-8")
    return tree / "new-only-copy.txt"


def edited(tree: Path) -> Path:
    (tree / ".gitignore").write_text("node_modules/\n.local/\nedited after the stop\n", "utf-8")
    return tree / ".gitignore"


# Spec: Sol r1 S1: a file added or edited in a tree after its purge stopped keeps the tree; only
# the tracked files the purge removed may be missing.
@pytest.mark.parametrize("work", [added, edited])
def test_work_put_into_a_tree_after_its_purge_stopped_is_kept(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    work: Callable[[Path], Path],
) -> None:
    retired = stopped_purge(worktrees, shared, monkeypatch, at=".gitignore")
    assert not (retired / "pkg" / "notes.txt").exists()
    kept = work(retired / "pkg")
    capsys.readouterr()

    worktrees.purge(shared, 0, act=True)
    worktrees.finish(shared, "pkg", act=True)

    assert capsys.readouterr().out.count("changes or untracked files") == 2
    assert kept.is_file()
    assert "wt/pkg" in git(shared, "branch", "--list", "wt/pkg")


# Spec: Sol r1 S2: one `just wt` command acts at a time, so another can't finish a purge that is
# still running, or reuse its name, until that purge has ended.
def test_a_purge_still_running_is_never_finished_by_another_command(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    monkeypatch.setattr(worktrees, "LOCK_WAIT_SECONDS", 0)
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)
    real_remove_all = worktrees.remove_all
    new_pkg = ["new", "pkg", "--owner", "a fictional builder", "--expires", EXPIRES.isoformat()]
    meanwhile: list[int] = []

    def another_command_comes(repository: Path, tree: Path, beside: list[Path], name: str) -> None:
        # This purge has passed its guards and marked pkg `purging`, and deleted nothing yet.
        meanwhile.extend(
            [worktrees.main(["purge", "--days", "0", "--yes"]), worktrees.main(new_pkg)]
        )
        real_remove_all(repository, tree, beside, name)

    monkeypatch.setattr(worktrees, "remove_all", another_command_comes)
    assert worktrees.main(["purge", "--days", "0", "--yes"]) == 0

    assert meanwhile == [1, 1]
    assert "another `just wt` command holds" in capsys.readouterr().err
    assert not os.path.lexists(shared.parent / ".local" / "wt-retired" / "pkg.retired")
    monkeypatch.setattr(worktrees, "remove_all", real_remove_all)
    assert worktrees.main(new_pkg) == 0


# Spec: 4b Sol r2 R2-1 and r3: a commit made after a purge stopped keeps the tree and its branch;
# the listing says the branch has changes and how a person would remove it.
def test_work_committed_after_a_purge_stopped_is_kept(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    retired = stopped_purge(worktrees, shared, monkeypatch)
    commit(retired / "pkg", "later.txt", "work done after the purge stopped\n")

    worktrees.purge(shared, 0, act=True)
    worktrees.finish(shared, "pkg", act=True)
    assert capsys.readouterr().out.count("adds changes") == 2
    worktrees.finish(shared, "pkg", act=False)

    out = capsys.readouterr().out
    assert "Branch wt/pkg: has changes" in out
    assert "The guards keep it; to remove it by hand" in out
    assert (retired / "pkg" / "later.txt").is_file()
    assert "wt/pkg" in git(shared, "branch", "--list", "wt/pkg")


# Spec: 4b Sol r4 R4-1: once the tree is gone, anything beside it came after the purge removed
# what was there; a purge keeps it, and the listing names a repository there for a look.
def test_a_repository_beside_a_tree_that_is_gone_is_kept(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    retired = stopped_purge(worktrees, shared, monkeypatch, at="pkg.retired")
    assert not (retired / "pkg").exists()
    nested = retired / "pkg.logs" / "notes"
    nested.mkdir(parents=True)
    git(nested, "init", "--quiet")

    worktrees.purge(shared, 0, act=True)
    assert "put beside after the purge removed the tree" in capsys.readouterr().out
    worktrees.finish(shared, "pkg", act=False)

    assert "Look before deleting, another repository" in capsys.readouterr().out
    assert (nested / ".git").is_dir()


# Spec: 4b Sol r4 R4-2: another repository's worktree where the tree was is no registration of
# this repository on wt/pkg; it is kept and named for a look.
def test_another_repositorys_worktree_at_the_tree_is_kept(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    retired = stopped_purge(worktrees, shared, monkeypatch)
    git(shared, "worktree", "move", str(retired / "pkg"), str(shared.parent / "moved-away"))
    other = shared.parent / "other-repository"
    other.mkdir()
    git(other, "init", "--quiet", "--initial-branch", "main")
    git(other, "config", "user.email", "ada@example.org")
    git(other, "config", "user.name", "Ada Fictional")
    commit(other, "theirs.txt", "theirs\n")
    git(other, "worktree", "add", "--quiet", "-b", "theirs", str(retired / "pkg"))
    (retired / "pkg" / "uncommitted.txt").write_text("their only copy\n", encoding="utf-8")

    worktrees.purge(shared, 0, act=True)
    worktrees.finish(shared, "pkg", act=True)
    assert capsys.readouterr().out.count("is no registered worktree on wt/pkg") == 2
    worktrees.finish(shared, "pkg", act=False)

    assert "Look before deleting, another repository" in capsys.readouterr().out
    assert (retired / "pkg" / "uncommitted.txt").is_file()


# Spec: 4b Sol r4 R4-3: the listing names every file left (up to its limit) and the tree's git
# status, and removes nothing.
def test_the_finish_dry_run_names_what_is_left(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    retired = stopped_purge(worktrees, shared, monkeypatch)
    (retired / "pkg" / "new-only-copy.txt").write_text("only here\n", encoding="utf-8")
    capsys.readouterr()

    worktrees.finish(shared, "pkg", act=False)

    out = capsys.readouterr().out
    assert "new-only-copy.txt" in out
    assert "?? new-only-copy.txt" in out
    assert (retired / "pkg" / "new-only-copy.txt").is_file()


# Spec: 4b Sol r6 R6-1: a `.git` that is a link is not the tree's own, so nothing is read through
# it, the listing shows no status, and the tree is kept.
def test_a_linked_git_is_neither_read_nor_followed(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    retired = stopped_purge(worktrees, shared, monkeypatch)
    outside = shared.parent / "outside-repository"
    outside.mkdir()
    git(outside, "init", "--quiet")
    (outside / "outside-only-filename.txt").write_text("not this tree's\n", encoding="utf-8")
    git_file = retired / "pkg" / ".git"
    git_file.chmod(0o644)
    git_file.unlink()
    link(outside / ".git", git_file)
    git(outside, "config", "core.worktree", str(outside))
    capsys.readouterr()

    worktrees.finish(shared, "pkg", act=True)
    assert "isn't its own" in capsys.readouterr().out
    worktrees.finish(shared, "pkg", act=False)

    out = capsys.readouterr().out
    assert "git status of the tree: not read" in out
    assert "outside-only-filename.txt" not in out
    assert (outside / "outside-only-filename.txt").is_file()


def overwrite(git_file: Path, text: bytes) -> None:
    # Opened in place: git hides `.git` on Windows, and a hidden file can't be created over.
    with git_file.open("r+b") as handle:
        handle.write(text)
        handle.truncate()


def git_file_copied(tree: Path, other: Path) -> Path:
    overwrite(tree / ".git", (other / ".git").read_bytes())
    return other


def git_files_swapped(tree: Path, other: Path) -> Path:
    ours, theirs = (tree / ".git").read_bytes(), (other / ".git").read_bytes()
    overwrite(tree / ".git", theirs)
    overwrite(other / ".git", ours)
    return other


def folders_swapped(tree: Path, other: Path) -> Path:
    # The path stays registered on wt/pkg, but the folder there is the other worktree's.
    aside = tree.with_name("aside")
    tree.rename(aside)
    other.rename(tree)
    aside.rename(other)
    return tree


# Spec: 4b Sol r5 R5-1 and the orchestrator (30 Oct): before anything is deleted, the tree must be
# registered on wt/pkg and its `.git` must name that registration, which names it back; a `.git`
# copied from or swapped with another worktree's, or the two folders swapped, keeps both trees.
@pytest.mark.parametrize("tamper", [git_file_copied, git_files_swapped, folders_swapped])
def test_another_worktrees_files_at_the_tree_are_kept(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tamper: Callable[[Path, Path], Path],
) -> None:
    retired = stopped_purge(worktrees, shared, monkeypatch)
    other = made(worktrees, shared, "other")
    (other / "their-work.txt").write_text("their only copy\n", encoding="utf-8")
    theirs = tamper(retired / "pkg", other)
    capsys.readouterr()

    worktrees.purge(shared, 0, act=True)
    worktrees.finish(shared, "pkg", act=True)

    assert capsys.readouterr().out.count("isn't its own") == 2
    assert (theirs / "their-work.txt").is_file()
    assert (theirs / "notes.txt").is_file()
    assert "wt/other" in git(shared, "branch", "--list", "wt/other")
    assert "wt/pkg" in git(shared, "branch", "--list", "wt/pkg")
