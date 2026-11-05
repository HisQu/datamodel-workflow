"""`just wt` (scripts/worktrees.py, BV-11): a package worktree is made from origin/v2 with its
owner file, and retired only when nothing in it can be lost; every guard fails closed on a real
case. The retention, marks and stopped retires: test_worktrees_retention.py; stopped purges:
test_worktrees_finish.py."""

from __future__ import annotations

import importlib
import shlex
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import EXPIRES, commit, git, link, made

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import ModuleType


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
    assert f'expires = "{EXPIRES.isoformat()}"' in owner
    assert not (tree / "node_modules").exists()
    with pytest.raises(worktrees.Refused, match="exists already"):
        made(worktrees, shared)


def unmerged(tree: Path, _shared: Path) -> None:
    commit(tree, "work.txt", "unpushed\n")


def changed(tree: Path, _shared: Path) -> None:
    (tree / "notes.txt").write_text("edited\n", encoding="utf-8")


def untracked(tree: Path, _shared: Path) -> None:
    (tree / "draft.txt").write_text("draft\n", encoding="utf-8")


def hidden_behind_index_flags(tree: Path, _shared: Path) -> None:
    git(tree, "update-index", "--assume-unchanged", "notes.txt")
    (tree / "notes.txt").write_text("edited where status can't see it\n", encoding="utf-8")


def staged_only(tree: Path, _shared: Path) -> None:
    # The edit lives only in the index: the working file is back as HEAD has it.
    (tree / "notes.txt").write_text("staged, nowhere else\n", encoding="utf-8")
    git(tree, "add", "notes.txt")
    (tree / "notes.txt").write_text("fictional\n", encoding="utf-8")


def ignored_outside_build_folders(tree: Path, _shared: Path) -> None:
    (tree / ".local").mkdir()
    (tree / ".local" / "result.txt").write_text("evidence\n", encoding="utf-8")


def link_in_a_build_folder(tree: Path, _shared: Path) -> None:
    # Inside an ignored build folder, where npm leaves its links: only the scan can see it.
    (tree.parent / "elsewhere").mkdir()
    (tree / "node_modules").mkdir()
    link(tree.parent / "elsewhere", tree / "node_modules" / "linked")


def repository_in_a_build_folder(tree: Path, _shared: Path) -> None:
    nested = tree / "node_modules" / "localrepo"
    nested.mkdir(parents=True)
    git(nested, "init", "--quiet")
    git(nested, "config", "user.email", "ada@example.org")
    git(nested, "config", "user.name", "Ada Fictional")
    commit(nested, "only-here.txt", "its only copy\n")


def bare_repository_in_a_build_folder(tree: Path, _shared: Path) -> None:
    # A bare repository has no `.git` entry: its HEAD, objects and refs give it away.
    git(tree, "init", "--quiet", "--bare", str(tree / "node_modules" / "mirror.git"))
    git(tree, "push", "--quiet", str(tree / "node_modules" / "mirror.git"), "HEAD:refs/heads/only")


def renamed_through(path: Path, name: str) -> None:
    """A case-only rename, through another name, as Windows needs it."""
    path.rename(path.with_name("renaming")).rename(path.with_name(name))


def bare_repository_with_a_lower_case_head(tree: Path, shared: Path) -> None:
    # On Windows git still finds `head` as the repository's HEAD (Sol round 4).
    bare_repository_in_a_build_folder(tree, shared)
    renamed_through(tree / "node_modules" / "mirror.git" / "HEAD", "head")


def git_file_with_an_upper_case_name(tree: Path, shared: Path) -> None:
    # A `.GIT` file pointing at a repository elsewhere, as a submodule's or a worktree's does: no
    # HEAD, objects or refs beside it, so only the casefolded `.git` check sees it (Sol round 5).
    checkout = tree / "node_modules" / "linked-checkout"
    checkout.mkdir(parents=True)
    (checkout / ".GIT").write_text(f"gitdir: {shared / '.git'}\n", encoding="utf-8")


def git_file_copied_from_another_worktree(tree: Path, shared: Path) -> None:
    # This repository's own, but another worktree's entry: its gitdir doesn't name this tree back
    # (4b Sol r5 R5-1).
    other = shared.parent / "other-worktree"
    git(shared, "worktree", "add", "--quiet", "-b", "wt/other", str(other), "origin/v2")
    # Opened in place: git hides `.git` on Windows, and a hidden file can't be created over.
    with (tree / ".git").open("r+b") as git_file:
        git_file.write((other / ".git").read_bytes())
        git_file.truncate()


def work_only_a_reflog_keeps(tree: Path, _shared: Path) -> None:
    commit(tree, "draft.txt", "a draft\n")
    git(tree, "reset", "--quiet", "--hard", "origin/v2")


def locked(tree: Path, shared: Path) -> None:
    git(shared, "worktree", "lock", str(tree))


def another_worktree_beside(tree: Path, shared: Path) -> None:
    git(shared, "worktree", "add", "--quiet", "-b", "wt/other", f"{tree}.logs", "origin/v2")


# Spec: BV-11's risk and Sol rounds 2 to 5: each guard fails closed on a real case and removes
# nothing, even with --yes.
@pytest.mark.parametrize(
    ("case", "reason"),
    [
        (unmerged, "adds changes"),
        (changed, "changes or untracked"),
        (untracked, "changes or untracked"),
        (hidden_behind_index_flags, "changes or untracked"),
        (staged_only, "staged changes"),
        (ignored_outside_build_folders, "ignored files outside build folders"),
        (link_in_a_build_folder, "a link"),
        (repository_in_a_build_folder, "another repository"),
        (bare_repository_in_a_build_folder, "another repository"),
        (bare_repository_with_a_lower_case_head, "another repository"),
        (git_file_with_an_upper_case_name, "another repository"),
        (git_file_copied_from_another_worktree, "another repository"),
        (work_only_a_reflog_keeps, "reflogs keep commits"),
        (locked, "is locked"),
        (another_worktree_beside, "other worktrees sit"),
    ],
)
def test_retire_refuses_whatever_could_be_lost_and_removes_nothing(
    worktrees: ModuleType, shared: Path, case: Callable[[Path, Path], None], reason: str
) -> None:
    tree = made(worktrees, shared)
    case(tree, shared)

    with pytest.raises(worktrees.Refused, match=reason):
        worktrees.retire(shared, "pkg", act=True)

    assert (tree / "notes.txt").is_file()
    assert (tree.parent / "pkg.owner.toml").is_file()
    assert "wt/pkg" in git(shared, "branch", "--list", "wt/pkg")


# Spec: PI-11 r1 S1: DMW's own check caches in a tree's `.local` (the record of passed checks,
# the checks' environments) move with it as `.venv` does; anything else there stops the retire
# and is named, so a dev server's state is kept.
def test_retire_moves_dmws_check_caches_and_names_other_local_state(
    worktrees: ModuleType, shared: Path
) -> None:
    caches = made(worktrees, shared, "cached")
    (caches / ".local" / "check-runs").mkdir(parents=True)
    (caches / ".local" / "check-runs" / "static-passes.json").write_text("{}\n", "utf-8")
    (caches / ".local" / "check-environments" / "tool").mkdir(parents=True)
    worktrees.retire(shared, "cached", act=True)
    assert (shared.parent / ".local" / "wt-retired" / "cached" / ".local" / "check-runs").is_dir()

    state = made(worktrees, shared, "served")
    (state / ".local" / "check-runs").mkdir(parents=True)
    (state / ".local" / "dmw").mkdir(parents=True)
    (state / ".local" / "dmw" / "settings.env").write_text("FICTIONAL=1\n", "utf-8")
    with pytest.raises(
        worktrees.Refused, match=r"ignored files outside build folders:\s+\.local/dmw"
    ):
        worktrees.retire(shared, "served", act=True)
    assert (state / ".local" / "dmw" / "settings.env").is_file()


# Spec: Sol round 2, R2-4: a tree reached through a link is refused before anything is read or
# removed through it; the registered tree elsewhere stays.
def test_retire_refuses_a_tree_reached_through_a_link(worktrees: ModuleType, shared: Path) -> None:
    elsewhere = shared.parent / "moved" / "pkg"
    git(shared, "worktree", "add", "--quiet", "-b", "wt/pkg", str(elsewhere), "origin/v2")
    (shared.parent / ".local" / "wt").mkdir(parents=True)
    link(elsewhere, shared.parent / ".local" / "wt" / "pkg")

    with pytest.raises(worktrees.Refused, match="links a delete could follow"):
        worktrees.retire(shared, "pkg", act=True)

    assert (elsewhere / "notes.txt").is_file()


# Spec: 4b Sol r1 S5: a retired package keeps its branch, so `new` refuses its name cleanly
# until the purge.
def test_new_refuses_the_name_of_a_retired_package(worktrees: ModuleType, shared: Path) -> None:
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)

    with pytest.raises(worktrees.Refused, match="wt/pkg exists already"):
        made(worktrees, shared)


# Spec: 4b Sol r2 R2-5: while any mark of an earlier package of that name is left, `new`
# refuses the name; the next purge finishes what is left, and then the name is free.
def test_new_waits_for_an_earlier_purge_of_its_name(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)
    real_remove = worktrees.remove

    def mark_held_open(path: Path) -> None:
        if path.name == "pkg.retired":
            message = "a file held open"
            raise PermissionError(message)
        real_remove(path)

    monkeypatch.setattr(worktrees, "remove", mark_held_open)
    worktrees.purge(shared, 0, act=True)
    assert git(shared, "branch", "--list", "wt/pkg") == ""
    with pytest.raises(worktrees.Refused, match="still retired"):
        made(worktrees, shared)

    monkeypatch.setattr(worktrees, "remove", real_remove)
    worktrees.purge(shared, worktrees.RETENTION_DAYS, act=True)
    assert "pkg: finished its stopped purge" in capsys.readouterr().out
    assert made(worktrees, shared).is_dir()


# Spec: BV-11: `list --stale` names what a checkup should retire, and reads another agent's
# owner file it can't parse as a note, not a failure.
def test_list_stale_names_merged_expired_and_unreadable_owner_files(
    worktrees: ModuleType, shared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made(worktrees, shared, "merged-one")
    expired = made(worktrees, shared, "expired-one")
    commit(expired, "work.txt", "unpushed\n")
    (expired.parent / "expired-one.owner.toml").write_text(
        'expires = "when it is pushed, or 2026-10-01"\n', encoding="utf-8"
    )
    unreadable = made(worktrees, shared, "unreadable-one")
    commit(unreadable, "work.txt", "unpushed\n")
    (unreadable.parent / "unreadable-one.owner.toml").write_text(
        'owner = "C:\\Users"\n', encoding="utf-8"
    )

    worktrees.listing(shared, stale_only=True)

    lines = capsys.readouterr().out.splitlines()
    assert f"merged-one: merged (expires {EXPIRES.isoformat()})" in lines
    assert "expired-one: expired (expires 2026-10-01)" in lines
    assert any(line.startswith("unreadable-one: unreadable owner file") for line in lines)


# Spec: 4b Sol r6 R6-2, R6-3: each printed path is one argument for the shell a person types it
# into, spaces and apostrophes included.
@pytest.mark.parametrize("name", ["space folder", "owner's folder"])
def test_printed_commands_quote_their_paths(name: str) -> None:
    leftovers = importlib.import_module("worktree_leftovers")
    path = Path("/fictional") / name / "pkg"
    command = leftovers.removal_command(path)
    if sys.platform == "win32":
        assert leftovers.quoted(name) == "'" + name.replace("'", "''") + "'"
        assert command.startswith("Remove-Item -LiteralPath '")
    else:
        assert leftovers.quoted(name) == shlex.quote(name)
        assert command == f"rm -rf -- {shlex.quote(str(path))}"
