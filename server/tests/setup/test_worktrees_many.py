"""`just wt retire a b c` (scripts/worktrees.py): each named package is retired by itself, and the
look for installs borrowed from a tree is taken right before each move and each purge, in every
worktree that isn't retired. What that look finds: test_worktrees_exemptions.py."""

from __future__ import annotations

import importlib
import os
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import FakeLords, git, link, made

if TYPE_CHECKING:
    import subprocess
    from pathlib import Path
    from types import ModuleType


def borrow(lender: Path, borrower: Path) -> Path:
    """An install in `borrower` that is a link into `lender`'s, as PK-4+5's was."""
    (lender / "frontend" / "node_modules").mkdir(parents=True, exist_ok=True)
    (borrower / "frontend").mkdir(exist_ok=True)
    link(lender / "frontend" / "node_modules", borrower / "frontend" / "node_modules")
    return borrower / "frontend" / "node_modules"


@pytest.fixture
def three(worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Packages a, b and c, with an install of b's borrowed by a fourth; their folder."""
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    trees = [made(worktrees, shared, package) for package in ("a", "b", "c")]
    borrow(trees[1], made(worktrees, shared, "borrower"))
    return trees[0].parent


# Spec: the orchestrator's brief (29 Dec 2026): `retire a b c` prints one line for each tree and
# one total; a refusal of one doesn't stop the others and fails the command. A dry run moves none.
@pytest.mark.parametrize("act", [False, True], ids=["dry run", "--yes"])
def test_a_retire_of_several_names_moves_all_but_the_refused(
    worktrees: ModuleType, three: Path, capsys: pytest.CaptureFixture[str], *, act: bool
) -> None:
    capsys.readouterr()

    assert worktrees.main(["retire", "a", "b", "c", *(["--yes"] if act else [])]) == 1

    said = capsys.readouterr()
    lines = said.out.splitlines()
    done = "Moved" if act else "Would move"
    assert [line.split(",")[0] for line in lines[:2]] == [f"{done} {three / p}" for p in "ac"]
    assert lines[2].startswith(f"{done} 2 of 3 trees: ")
    assert len(lines) == (3 if act else 4)  # a dry run's last line says how to act
    assert said.err.startswith("Refused: b: links in other worktrees lead into it")
    moved = [(three.parent / "wt-retired" / package).is_dir() for package in ("a", "b", "c")]
    assert moved == [act, False, act]


# Spec: the same brief: all names are checked before anything happens, so a mistyped one stops
# the command with nothing moved.
@pytest.mark.usefixtures("three")
def test_a_bad_name_among_several_stops_the_retire_before_it_begins(
    worktrees: ModuleType, shared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit):
        worktrees.main(["retire", "a", "../c", "--yes"])

    assert (
        "a package name is lower-case letters, digits and dashes: ../c" in capsys.readouterr().err
    )
    assert not (shared.parent / ".local" / "wt-retired").exists()


# Spec: the review of the design (29 Dec 2026, finding 4): `new` runs beside a retire, so a
# borrower made while Lords takes its copies back is seen before the move.
def test_a_borrower_made_just_before_the_move_keeps_the_tree(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = made(worktrees, shared)

    def borrowed_meanwhile(
        command: list[str], **options: object
    ) -> subprocess.CompletedProcess[str]:
        if "--apply" in command:
            borrow(tree, made(worktrees, shared, "borrower"))
        return FakeLords()(command, **options)

    monkeypatch.setattr(importlib.import_module("worktree_lords"), "capture", borrowed_meanwhile)

    with pytest.raises(worktrees.Refused, match="links in other worktrees lead into it"):
        worktrees.retire(shared, "pkg", act=True)
    assert (tree / "notes.txt").is_file()


# Spec: the orchestrator's ruling (29 Dec 2026): a purge takes the same look as a retire, so a
# tree someone borrows from after it was retired stays.
def test_a_purge_keeps_a_retired_tree_another_worktree_borrows_from(
    worktrees: ModuleType, shared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made(worktrees, shared)
    worktrees.retire(shared, "pkg", act=True)
    retired_tree = shared.parent / ".local" / "wt-retired" / "pkg"
    borrow(retired_tree, made(worktrees, shared, "borrower"))

    worktrees.purge(shared, 0, act=True)

    assert "pkg: kept: links in other worktrees lead into it" in capsys.readouterr().out
    assert (retired_tree / "notes.txt").is_file()


# Spec: the same ruling: a tree in .local/wt-retired is not looked into, since a retire refuses a
# tree that holds a link; the folder decides, so a tree moved back is looked into again.
def test_a_retired_tree_is_not_searched_until_it_is_moved_back(
    worktrees: ModuleType, shared: Path
) -> None:
    lender = made(worktrees, shared)
    borrower = made(worktrees, shared, "borrower")
    worktrees.retire(shared, "borrower", act=True)
    retired_borrower = shared.parent / ".local" / "wt-retired" / "borrower"
    borrowed = borrow(lender, retired_borrower)

    worktrees.retire(shared, "pkg", act=False)

    git(shared, "worktree", "move", str(retired_borrower), str(borrower))
    with pytest.raises(worktrees.Refused, match="links in other worktrees lead into it") as refused:
        worktrees.retire(shared, "pkg", act=False)
    assert str(borrower / borrowed.relative_to(retired_borrower)) in str(refused.value)


# Spec: WT-L: an install that can't be read could be a borrowed one, so the tree stays.
def test_an_install_that_cant_be_read_keeps_the_tree(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = made(worktrees, shared)
    unreadable = made(worktrees, shared, "other") / "frontend" / "node_modules"
    unreadable.mkdir(parents=True)
    real_scandir = os.scandir

    def denied(path: str | Path) -> object:
        if str(path) == str(unreadable):
            message = "access is denied"
            raise PermissionError(message)
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", denied)

    with pytest.raises(worktrees.Refused, match="can't be searched for links"):
        worktrees.retire(shared, "pkg", act=True)
    assert (tree / "notes.txt").is_file()
