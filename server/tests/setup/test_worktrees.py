"""`just wt` (scripts/worktrees.py, BV-11): a package worktree is made from origin/v2 with its owner
file, and retired only when nothing in it can be lost; every guard fails closed on a real case."""

from __future__ import annotations

import datetime
import importlib
import os
import stat
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable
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


# Spec: BV-11 option D (the orchestrator, 30 Oct): merged by content (a squash on origin/v2
# counts); a dry run moves nothing; --yes moves the tree and what sits beside it to
# .local/wt-retired, keeping its branch and registration, so what the guards can't see stays
# recoverable. `purge` keeps it until the retention, then removes the tree with its build
# folders and read-only files, what sits beside it (a read-only owner file too), its own
# registration and its branch, and leaves another worktree's registration alone.
def test_retire_moves_a_merged_tree_aside_and_purge_removes_it_after_the_retention(
    worktrees: ModuleType, shared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tree = made(worktrees, shared)
    retired = shared.parent / ".local" / "wt-retired"
    commit(tree, "work.txt", "landed\n")
    commit(shared, "work.txt", "landed\n")
    git(shared, "update-ref", "refs/remotes/origin/v2", "HEAD")
    installed = tree / "frontend" / "node_modules" / "left-pad"
    installed.mkdir(parents=True)
    (installed / "index.js").write_text("fictional\n", encoding="utf-8")
    (installed / "index.js").chmod(stat.S_IREAD)
    (tree.parent / "pkg.logs").mkdir()
    (tree.parent / "pkg.logs" / "run.log").write_text("fictional\n", encoding="utf-8")
    (tree.parent / "pkg.owner.toml").chmod(stat.S_IREAD)
    other = made(worktrees, shared, "other")
    other.rename(other.parent / "other-moved")

    worktrees.retire(shared, "pkg", act=False)
    assert "Would move" in capsys.readouterr().out
    assert installed.is_dir()

    worktrees.retire(shared, "pkg", act=True)
    assert not tree.exists()
    assert (retired / "pkg" / "frontend" / "node_modules" / "left-pad" / "index.js").is_file()
    assert (retired / "pkg.logs" / "run.log").is_file()
    assert (retired / "pkg.owner.toml").is_file()
    today = datetime.datetime.now(tz=datetime.UTC).date().isoformat()
    assert (retired / "pkg.retired").read_text(encoding="utf-8").strip() == f"retired {today}"
    assert "wt/pkg" in git(shared, "branch", "--list", "wt/pkg")
    assert git(retired / "pkg", "rev-parse", "--abbrev-ref", "HEAD").strip() == "wt/pkg"

    worktrees.purge(shared, worktrees.RETENTION_DAYS, act=True)
    assert "pkg: kept until" in capsys.readouterr().out
    assert (retired / "pkg").is_dir()

    worktrees.purge(shared, 0, act=True)
    assert "pkg: removed" in capsys.readouterr().out
    assert not os.path.lexists(retired / "pkg")
    assert not (retired / "pkg.logs").exists()
    assert not (retired / "pkg.owner.toml").exists()
    assert not (retired / "pkg.retired").exists()
    assert git(shared, "branch", "--list", "wt/pkg") == ""
    registered = git(shared, "worktree", "list", "--porcelain")
    assert "wt/pkg" not in registered
    assert "refs/heads/wt/other" in registered


# Spec: BV-11 option D: a purge guards again, so work a retired worktree gained since its
# retire keeps it, and the purge says why.
def test_purge_keeps_a_retired_tree_that_gained_work(
    worktrees: ModuleType, shared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)
    retired_tree = shared.parent / ".local" / "wt-retired" / "pkg"
    commit(retired_tree, "later.txt", "work done after the retire\n")

    worktrees.purge(shared, 0, act=True)

    assert "pkg: kept:" in capsys.readouterr().out
    assert (retired_tree / "later.txt").is_file()
    assert "wt/pkg" in git(shared, "branch", "--list", "wt/pkg")


# Spec: 4b Sol r1 S1: a purge refuses a linked .local/wt-retired before it lists or reads
# anything there, so nothing behind the link is read or shown.
def test_purge_reads_nothing_through_a_linked_retired_folder(
    worktrees: ModuleType, shared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made(worktrees, shared)
    elsewhere = shared.parent / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "pkg.retired").write_text("FICTIONAL_PRIVATE_MARKER\n", encoding="utf-8")
    link(elsewhere, shared.parent / ".local" / "wt-retired")

    with pytest.raises(worktrees.Refused, match="links a delete could follow") as caught:
        worktrees.purge(shared, 0, act=False)

    assert "FICTIONAL_PRIVATE_MARKER" not in str(caught.value) + capsys.readouterr().out


# Spec: 4b Sol r1 S4: a mark `retire` didn't write is reported for its package, without its
# text, and the purge goes on with the others.
def test_a_malformed_mark_is_reported_and_the_others_are_purged(
    worktrees: ModuleType, shared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)
    retired = shared.parent / ".local" / "wt-retired"
    (retired / "a.retired").write_text("FICTIONAL_PRIVATE_MARKER\n", encoding="utf-8")

    worktrees.purge(shared, 0, act=True)

    out = capsys.readouterr().out
    assert "a: kept: its mark is not one `retire` writes" in out
    assert "FICTIONAL_PRIVATE_MARKER" not in out
    assert "pkg: removed" in out


# Spec: 4b Sol r1 S2: a purge that stops part way keeps its mark at `purging`, and the next
# purge finishes it, though tracked files are gone already; nothing is skipped silently.
def test_a_purge_that_stops_part_way_is_finished_by_the_next(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)
    retired = shared.parent / ".local" / "wt-retired"
    real_remove = worktrees.remove
    removed: list[str] = []

    def stops_at_the_second_tracked_file(path: Path) -> None:
        # The owner file goes first, then one tracked file; the other is held open.
        if len(removed) == 2:
            message = "a file held open"
            raise PermissionError(message)
        removed.append(path.name)
        real_remove(path)

    monkeypatch.setattr(worktrees, "remove", stops_at_the_second_tracked_file)
    worktrees.purge(shared, 0, act=True)
    assert "pkg: kept: stopped part way" in capsys.readouterr().out
    assert (retired / "pkg.retired").read_text(encoding="utf-8").startswith("purging ")
    tracked = [retired / "pkg" / ".gitignore", retired / "pkg" / "notes.txt"]
    assert sum(path.exists() for path in tracked) == 1

    monkeypatch.setattr(worktrees, "remove", real_remove)
    worktrees.purge(shared, 0, act=True)
    assert "pkg: removed" in capsys.readouterr().out
    assert not os.path.lexists(retired / "pkg")
    assert not (retired / "pkg.retired").exists()
    assert git(shared, "branch", "--list", "wt/pkg") == ""


# Spec: 4b Sol r1 S3: a retire that stops part way keeps its mark at `retiring`; a purge keeps
# it and says so, and the next retire finishes it, its retention counted from then.
def test_a_retire_that_stops_part_way_is_finished_by_the_next(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tree = made(worktrees, shared)
    retired = shared.parent / ".local" / "wt-retired"
    real_rename = type(tree).rename

    def owner_file_held_open(path: Path, target: Path) -> Path:
        if path.name == "pkg.owner.toml":
            message = "a file held open"
            raise PermissionError(message)
        return real_rename(path, target)

    monkeypatch.setattr(type(tree), "rename", owner_file_held_open)
    with pytest.raises(worktrees.Refused, match="retire pkg --yes` finishes it"):
        worktrees.retire(shared, "pkg", act=True)
    assert (retired / "pkg" / "notes.txt").is_file()
    assert (tree.parent / "pkg.owner.toml").is_file()
    worktrees.purge(shared, 0, act=True)
    assert "pkg: kept: its retire stopped part way" in capsys.readouterr().out

    monkeypatch.setattr(type(tree), "rename", real_rename)
    worktrees.retire(shared, "pkg", act=True)
    assert (retired / "pkg.owner.toml").is_file()
    today = datetime.datetime.now(tz=datetime.UTC).date().isoformat()
    assert (retired / "pkg.retired").read_text(encoding="utf-8").strip() == f"retired {today}"


# Spec: 4b Sol r1 S5: a retired package keeps its branch, so `new` refuses its name cleanly
# until the purge.
def test_new_refuses_the_name_of_a_retired_package(worktrees: ModuleType, shared: Path) -> None:
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)

    with pytest.raises(worktrees.Refused, match="wt/pkg exists already"):
        made(worktrees, shared)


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
    assert "merged-one: merged (expires 2026-11-04)" in lines
    assert "expired-one: expired (expires 2026-10-01)" in lines
    assert any(line.startswith("unreadable-one: unreadable owner file") for line in lines)
