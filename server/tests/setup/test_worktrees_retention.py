"""`just wt` retire and purge (BV-11 option D): a retired worktree waits in .local/wt-retired
for the retention, a purge guards it again, and a mark's stage lets a retire or purge that
stopped part way be finished by the next."""

from __future__ import annotations

import datetime
import os
import stat
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import commit, git, link, made, stopped_retire

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType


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


# Spec: 4b Sol r1 S2, r3 and the orchestrator (30 Oct): a purge that stops part way keeps its
# mark at `purging`; later purges keep it, deleting nothing on their own; `purge --finish`
# lists what is left and the commands that remove it, and removes nothing itself.
def test_a_purge_that_stops_part_way_waits_for_a_person(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tree = made(worktrees, shared)
    (tree / "node_modules").mkdir()
    (tree / "node_modules" / "fictional.js").write_text("fictional\n", encoding="utf-8")
    worktrees.retire(shared, "pkg", act=True)
    retired = shared.parent / ".local" / "wt-retired"
    real_remove = worktrees.remove
    removed: list[str] = []

    def stops_at_the_third_removal(path: Path) -> None:
        # The owner file goes, then one entry of the tree; the next is held open.
        if len(removed) == 2:
            message = "a file held open"
            raise PermissionError(message)
        removed.append(path.name)
        real_remove(path)

    monkeypatch.setattr(worktrees, "remove", stops_at_the_third_removal)
    worktrees.purge(shared, 0, act=True)
    assert "pkg: kept: stopped part way" in capsys.readouterr().out
    assert (retired / "pkg.retired").read_text(encoding="utf-8").startswith("purging ")
    monkeypatch.setattr(worktrees, "remove", real_remove)

    worktrees.purge(shared, 0, act=True)
    assert "`just wt purge --finish pkg` lists what is left" in capsys.readouterr().out
    assert (retired / "pkg").is_dir()

    worktrees.finish(shared, "pkg")
    out = capsys.readouterr().out
    assert "What is left of pkg" in out
    assert "To remove it by hand" in out
    assert f"worktree remove --force {retired / 'pkg'}" in out
    assert "branch -D wt/pkg" in out
    assert (retired / "pkg").is_dir()
    assert (retired / "pkg.retired").is_file()
    assert "wt/pkg" in git(shared, "branch", "--list", "wt/pkg")


# Spec: the orchestrator (30 Oct): `--finish` never deletes, so `--yes` with it is refused.
def test_finish_refuses_yes(worktrees: ModuleType) -> None:
    with pytest.raises(SystemExit):
        worktrees.main(["purge", "--finish", "pkg", "--yes"])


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


# Spec: 4b Sol r2 S4: a mark that can't be read is one line for its package, and the purge goes
# on with the others.
def test_an_unreadable_mark_is_reported_and_the_others_are_purged(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)
    retired = shared.parent / ".local" / "wt-retired"
    worktrees.write_mark(retired / "a.retired", worktrees.Stage.RETIRED, datetime.date(2026, 1, 1))
    real_read = type(retired).read_text

    def held_open(path: Path, *args: object, **kwargs: object) -> str:
        if path.name == "a.retired":
            message = "held open without read sharing"
            raise PermissionError(message)
        return real_read(path, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(type(retired), "read_text", held_open)
    worktrees.purge(shared, 0, act=True)

    out = capsys.readouterr().out
    assert "a: kept: its mark is not one `retire` writes" in out
    assert "pkg: removed" in out


# Spec: 4b Sol r2 R2-1 and r3: after a purge stopped, nothing removes the tree on its own, and
# a finish says the branch has changes origin/v2 lacks: a commit made after the stop stays.
def test_work_added_after_a_purge_stopped_is_never_removed_on_its_own(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)
    retired_tree = shared.parent / ".local" / "wt-retired" / "pkg"
    real_remove = worktrees.remove

    def stops_at_once(_path: Path) -> None:
        message = "a file held open"
        raise PermissionError(message)

    monkeypatch.setattr(worktrees, "remove", stops_at_once)
    worktrees.purge(shared, 0, act=True)
    monkeypatch.setattr(worktrees, "remove", real_remove)
    commit(retired_tree, "later.txt", "work done after the purge stopped\n")

    worktrees.purge(shared, 0, act=True)
    assert "stopped part way" in capsys.readouterr().out
    worktrees.finish(shared, "pkg")
    assert "Branch wt/pkg: has changes" in capsys.readouterr().out

    assert (retired_tree / "later.txt").is_file()
    assert "wt/pkg" in git(shared, "branch", "--list", "wt/pkg")


# Spec: 4b Sol r3 R3-1: a mark's draft is a new file under a random name, so a hard link left
# where a draft might go never carries the write to the file it points at.
def test_a_mark_write_never_goes_through_a_link_to_another_file(
    worktrees: ModuleType, shared: Path
) -> None:
    made(worktrees, shared)
    retired = shared.parent / ".local" / "wt-retired"
    retired.mkdir(parents=True)
    owner_file = shared.parent / "someone-else.toml"
    owner_file.write_text('owner = "only copy"\n', encoding="utf-8")
    os.link(owner_file, retired / "pkg.retired.writing")

    worktrees.retire(shared, "pkg", act=True)

    assert owner_file.read_text(encoding="utf-8") == 'owner = "only copy"\n'
    assert (retired / "pkg.retired").read_text(encoding="utf-8").startswith("retired ")


# Spec: 4b Sol r2 R2-2: a retire that finishes another refuses a linked .local/wt before it
# looks for anything there, so nothing behind the link moves.
def test_a_resumed_retire_moves_nothing_through_a_linked_worktree_folder(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = stopped_retire(worktrees, shared, monkeypatch)
    real_folder, outside = tree.parent.with_name("wt-real"), shared.parent / "outside"
    tree.parent.rename(real_folder)
    outside.mkdir()
    (outside / "pkg.owner.toml").write_text('owner = "not this package"\n', encoding="utf-8")
    link(outside, tree.parent)

    with pytest.raises(worktrees.Refused, match="links a delete could follow"):
        worktrees.retire(shared, "pkg", act=True)

    assert (outside / "pkg.owner.toml").is_file()


# Spec: 4b Sol r2 R2-3: a mark is replaced whole, so a write that fails keeps the stage it had,
# and the next retire finishes.
def test_a_failed_mark_write_keeps_the_stage_it_had(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = made(worktrees, shared)
    mark = shared.parent / ".local" / "wt-retired" / "pkg.retired"
    real_replace = type(tree).replace
    writes: list[str] = []

    def disk_full_on_the_second_write(path: Path, target: Path) -> Path:
        writes.append(path.name)
        if len(writes) == 2:
            message = "no space left on the device"
            raise OSError(message)
        return real_replace(path, target)

    monkeypatch.setattr(type(tree), "replace", disk_full_on_the_second_write)
    with pytest.raises(worktrees.Refused, match="finishes it"):
        worktrees.retire(shared, "pkg", act=True)
    assert mark.read_text(encoding="utf-8").startswith("retiring ")

    monkeypatch.setattr(type(tree), "replace", real_replace)
    worktrees.retire(shared, "pkg", act=True)
    assert mark.read_text(encoding="utf-8").startswith("retired ")


# Spec: 4b Sol r2 R2-4: a retire finishes only when the tree is where the retire put it; a tree
# in neither place keeps the mark at `retiring` and says where to look.
def test_a_resumed_retire_finds_the_tree_before_it_finishes(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stopped_retire(worktrees, shared, monkeypatch)
    retired = shared.parent / ".local" / "wt-retired"
    git(shared, "worktree", "move", str(retired / "pkg"), str(shared.parent / "somewhere-else"))

    with pytest.raises(worktrees.Refused, match="in neither"):
        worktrees.retire(shared, "pkg", act=True)

    assert (retired / "pkg.retired").read_text(encoding="utf-8").startswith("retiring ")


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


# Spec: 4b Sol r4 R4-1: a finish scans what sits beside, also when the tree is gone already,
# and names a repository there for a look; it removes nothing.
def test_a_finish_names_a_repository_beside_a_tree_that_is_gone(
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

    worktrees.finish(shared, "pkg")

    assert "Look before deleting, another repository" in capsys.readouterr().out
    assert (nested / ".git").is_dir()


# Spec: 4b Sol r4 R4-2: the tree's `.git` is exempt only as this repository's registration;
# another repository's worktree at that path is named for a look, and stays.
def test_a_finish_names_another_repositorys_worktree_at_the_tree(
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

    worktrees.finish(shared, "pkg")

    assert "Look before deleting, another repository" in capsys.readouterr().out
    assert (retired / "pkg" / "uncommitted.txt").is_file()


# Spec: 4b Sol r4 R4-3: a finish names every file left (up to its limit) and the tree's git
# status, so work added after the stop is seen before anyone removes it by hand.
def test_a_finish_dry_run_names_what_it_would_remove(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    retired = stopped_purge(worktrees, shared, monkeypatch)
    (retired / "pkg" / "new-only-copy.txt").write_text("only here\n", encoding="utf-8")
    capsys.readouterr()

    worktrees.finish(shared, "pkg")

    out = capsys.readouterr().out
    assert "new-only-copy.txt" in out
    assert "?? new-only-copy.txt" in out
    assert (retired / "pkg" / "new-only-copy.txt").is_file()


# Spec: 4b Sol r4 R4-4: a purge whose mark can't be written removes nothing and says to purge
# again, not to finish a purge that never began.
def test_a_mark_that_cant_be_written_stops_the_purge_before_it_removes_anything(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)
    retired = shared.parent / ".local" / "wt-retired"

    def no_space(*_args: object, **_kwargs: object) -> tuple[int, str]:
        message = "no space left on the device"
        raise OSError(message)

    monkeypatch.setattr(worktrees.tempfile, "mkstemp", no_space)
    worktrees.purge(shared, 0, act=True)

    assert "nothing was removed, so purge again" in capsys.readouterr().out
    assert (retired / "pkg.retired").read_text(encoding="utf-8").startswith("retired ")
    assert (retired / "pkg" / "notes.txt").is_file()


# Spec: 4b Sol r4 R4-5: a draft a killed mark write left is named for a person to remove, and
# nothing removes it by pattern.
def test_a_leftover_draft_is_reported_not_removed(
    worktrees: ModuleType, shared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)
    draft = shared.parent / ".local" / "wt-retired" / ".pkg.retired.k1ll3d"
    draft.write_text("retiring 2026-10-30\n", encoding="utf-8")

    worktrees.purge(shared, 0, act=True)

    assert ".pkg.retired.k1ll3d: a draft an interrupted mark write left" in capsys.readouterr().out
    assert draft.is_file()
