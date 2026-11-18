"""`just wt`'s housekeeping on a step's way (scripts/worktrees.py `on_the_way`): each part begins
tries only within its budget, a stopped purge comes first, and a stopped retire is named, never
finished there. What it retires and purges, and the guards: test_worktrees_retention.py."""

from __future__ import annotations

import datetime
import os
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import (
    EXPIRES,
    expire,
    git,
    made,
    stopped_purge,
    stopped_retire,
)

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

NEW = ["--owner", "a fictional builder", "--expires", EXPIRES.isoformat()]


def clock(worktrees: ModuleType, monkeypatch: pytest.MonkeyPatch, readings: list[float]) -> None:
    """The step's clock reads `readings` one by one, then the last for ever."""

    def monotonic() -> float:
        return readings.pop(0) if len(readings) > 1 else readings[0]

    monkeypatch.setattr(worktrees, "time", SimpleNamespace(monotonic=monotonic), raising=False)


# Spec: the gate-tool-lanes brief (18 Nov 2026) and Sol's round on it (P2): `wt new` ends soon after
# its tree is made. On 17 Nov each `wt new` tried all 147 expired worktrees on its way, each
# refused, 11 s apiece. The retire and the purge each begin tries only within ON_THE_WAY_SECONDS:
# once a part's budget is spent it begins nothing more and says how many wait.
def test_a_spent_budget_begins_nothing_more_and_says_what_waits(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    retired = shared.parent / ".local" / "wt-retired"
    made(worktrees, shared, "c-gone")
    worktrees.retire(shared, "c-gone", act=True)
    due = worktrees.today() - datetime.timedelta(days=worktrees.RETENTION_DAYS)
    worktrees.write_mark(retired / "c-gone.retired", worktrees.Stage.RETIRED, due)
    noted = made(worktrees, shared, "a-noted")
    (noted / "OWNER.txt").write_text("a fictional helper's own owner note\n", encoding="utf-8")
    made(worktrees, shared, "b-done")
    for package in ("a-noted", "b-done"):
        expire(shared, package)
    # The retire's budget is set at 0 and checked before a-noted (0) and b-done (100); the
    # purge's is set at 100 and checked before c-gone (200).
    clock(worktrees, monkeypatch, [0, 0, 100, 100, 200])

    assert worktrees.main(["new", "d", *NEW]) == 0

    out = capsys.readouterr().out
    assert "a-noted: expired and merged, kept" in out
    assert (shared.parent / ".local" / "wt" / "b-done").is_dir()
    assert "On the way: 1 more expired worktrees wait" in out
    assert (retired / "c-gone").is_dir()
    assert "On the way: 1 more retired packages wait" in out


# Spec: Sol's round on the brief (P1, 18 Nov 2026), the orchestrator's decision: a step never
# finishes a retire that stopped part way, since its owner may have renewed it and worked on;
# it names the package and the command that shows what is left, which runs the full guards.
def test_a_step_names_a_stopped_retire_and_leaves_its_tree(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    tree = made(worktrees, shared)  # its owner file renewed: a month to go
    retired = shared.parent / ".local" / "wt-retired"
    retired.mkdir()
    worktrees.write_mark(retired / "pkg.retired", worktrees.Stage.RETIRING, worktrees.today())

    assert worktrees.main(["new", "c", *NEW]) == 0

    assert (tree / "notes.txt").is_file()
    assert (tree.parent / "pkg.owner.toml").is_file()
    assert (retired / "pkg.retired").read_text(encoding="utf-8").startswith("retiring ")
    out = capsys.readouterr().out
    assert "pkg: kept: its retire stopped part way; `just wt retire pkg` shows what is left" in out


# Spec: the brief (18 Nov 2026): within its budget a step's purge reaches a purge that stopped
# part way before any other package, so one its guards keep can't spend every step's turn first.
def test_a_steps_purge_finishes_a_stopped_purge_first(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    retired = stopped_purge(worktrees, shared, monkeypatch)
    made(worktrees, shared, "a-due")
    worktrees.retire(shared, "a-due", act=True)
    due = worktrees.today() - datetime.timedelta(days=worktrees.RETENTION_DAYS)
    worktrees.write_mark(retired / "a-due.retired", worktrees.Stage.RETIRED, due)

    assert worktrees.main(["new", "c", *NEW]) == 0

    assert not os.path.lexists(retired / "pkg.retired")
    assert (retired / "a-due").is_dir()


# Spec: Sol's round on the brief (P1, inherited, 18 Nov 2026): the explicit resume of a stopped
# retire checks that the moved tree is this package's worktree on its own branch before it moves
# anything beside it.
def test_a_resumed_retire_moves_nothing_beside_a_tree_on_another_branch(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = stopped_retire(worktrees, shared, monkeypatch)
    git(shared.parent / ".local" / "wt-retired" / "pkg", "checkout", "-q", "-b", "another")

    with pytest.raises(worktrees.Refused, match="in neither"):
        worktrees.retire(shared, "pkg", act=True)

    assert (tree.parent / "pkg.owner.toml").is_file()
