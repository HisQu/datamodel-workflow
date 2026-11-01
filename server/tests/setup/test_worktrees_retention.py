"""`just wt` retire and purge (BV-11 option D): a retired worktree waits in .local/wt-retired
for the retention, a purge guards it again, each `new` and `retire --yes` purges on its way, and
a mark's stage lets a retire that stopped part way be finished by the next. A purge that stopped
part way: test_worktrees_finish.py."""

from __future__ import annotations

import datetime
import os
import stat
import tempfile
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import EXPIRES, commit, git, link, made, stopped_retire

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


# Spec: Johannes (30 Oct, "it should still do its job without someone actually needing to do
# that manual step!"): every `new` and `retire --yes` purges one package that is due, naming only
# what it did; a dry-run retire purges nothing; a purge that can't run doesn't undo the step.
def test_new_and_retire_purge_one_due_package_on_their_way(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    retired = shared.parent / ".local" / "wt-retired"
    due = worktrees.today() - datetime.timedelta(days=worktrees.RETENTION_DAYS)
    for package in ("a", "b"):
        made(worktrees, shared, package)
        worktrees.retire(shared, package, act=True)
        worktrees.write_mark(retired / f"{package}.retired", worktrees.Stage.RETIRED, due)
    made(worktrees, shared, "c")
    new_d = ["new", "d", "--owner", "a fictional builder", "--expires", EXPIRES.isoformat()]

    assert worktrees.main(["retire", "c"]) == 0
    assert (retired / "a").is_dir()
    assert (retired / "b").is_dir()
    capsys.readouterr()

    assert worktrees.main(new_d) == 0
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("a: removed") for line in lines)
    assert not any(line.startswith("b:") for line in lines)
    assert (retired / "b").is_dir()

    assert worktrees.main(["retire", "c", "--yes"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("b: removed") for line in lines)
    assert not any(line.startswith("c:") for line in lines)
    assert (retired / "c").is_dir()

    retired.rename(shared.parent / "elsewhere")
    link(shared.parent / "elsewhere", retired)
    assert worktrees.main(["new", "e", *new_d[2:]]) == 0
    assert (retired.parent / "wt" / "e").is_dir()
    assert "Kept on the way: links a delete could follow" in capsys.readouterr().err


def expire(shared: Path, package: str) -> None:
    owner_file = shared.parent / ".local" / "wt" / f"{package}.owner.toml"
    owner_file.write_text('owner = "a fictional builder"\nexpires = "2026-10-01"\n', "utf-8")


# Spec: the orchestrator (30 Oct, PI-11): every `new` and `retire --yes` also retires one package
# worktree that is merged into origin/v2 and past its owner file's date, under retire's guards. One
# its guards keep, like batch 3's with an owner note inside the tree, is named with where such
# files belong; unmerged or unexpired trees are left alone.
def test_a_step_retires_one_merged_expired_worktree_on_its_way(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    retired = shared.parent / ".local" / "wt-retired"
    noted = made(worktrees, shared, "a-noted")
    (noted / "OWNER.txt").write_text("a fictional helper's own owner note\n", encoding="utf-8")
    unmerged = made(worktrees, shared, "b-unmerged")
    commit(unmerged, "work.txt", "not on origin/v2\n")
    for package in ("a-noted", "b-unmerged", "c-done", "d-done"):
        if package.endswith("done"):
            made(worktrees, shared, package)
        expire(shared, package)
    made(worktrees, shared, "e-active")
    new_f = ["new", "f", "--owner", "a fictional builder", "--expires", EXPIRES.isoformat()]

    assert worktrees.main(new_f) == 0

    out = capsys.readouterr().out
    assert "a-noted: expired and merged, kept: changes or untracked files" in out
    assert "a-noted.scratch or a-noted.logs beside the tree" in out
    assert (retired / "c-done").is_dir()
    assert not (retired / "d-done").exists()
    assert worktrees.main(["retire", "e-active", "--yes"]) == 0
    assert (retired / "e-active").is_dir()
    assert (retired / "d-done").is_dir()
    assert (noted / "OWNER.txt").is_file()
    assert unmerged.is_dir()


# Spec: PI-11 r1 S2: a retire on a step's way that began moving a tree is the step's one retire,
# however it ended; the next expired, merged tree waits for the next step.
def test_a_step_begins_one_retire_even_when_it_stops(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    for package in ("a-held", "b-ready"):
        made(worktrees, shared, package)
        expire(shared, package)
    real_rename = type(shared).rename

    def owner_file_held_open(path: Path, target: Path) -> Path:
        if path.name == "a-held.owner.toml":
            message = "a file held open"
            raise PermissionError(message)
        return real_rename(path, target)

    monkeypatch.setattr(type(shared), "rename", owner_file_held_open)
    new_c = ["new", "c", "--owner", "a fictional builder", "--expires", EXPIRES.isoformat()]
    assert worktrees.main(new_c) == 0

    retired = shared.parent / ".local" / "wt-retired"
    assert (retired / "a-held.retired").read_text(encoding="utf-8").startswith("retiring ")
    assert (shared.parent / ".local" / "wt" / "b-ready").is_dir()
    assert not os.path.lexists(retired / "b-ready.retired")


# Spec: Sol r1 S3: a step's purge counts a removal that began, however it ended, so one step
# removes from one package at most.
def test_a_step_begins_one_removal_even_when_it_stops(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    retired = shared.parent / ".local" / "wt-retired"
    due = worktrees.today() - datetime.timedelta(days=worktrees.RETENTION_DAYS)
    for package in ("a", "b"):
        made(worktrees, shared, package)
        worktrees.retire(shared, package, act=True)
        worktrees.write_mark(retired / f"{package}.retired", worktrees.Stage.RETIRED, due)
    real_remove = worktrees.remove

    def notes_held_open(path: Path) -> None:
        if path.name == "notes.txt":
            message = "a file held open"
            raise PermissionError(message)
        real_remove(path)

    monkeypatch.setattr(worktrees, "remove", notes_held_open)
    new_c = ["new", "c", "--owner", "a fictional builder", "--expires", EXPIRES.isoformat()]
    assert worktrees.main(new_c) == 0

    stages = sorted((retired / f"{p}.retired").read_text(encoding="utf-8").split()[0] for p in "ab")
    assert stages == ["purging", "retired"]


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

    monkeypatch.setattr(tempfile, "mkstemp", no_space)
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
