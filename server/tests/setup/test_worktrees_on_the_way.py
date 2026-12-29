"""`just wt tidy`, the housekeeping (scripts/worktrees.py `on_the_way`): each part begins tries
only within its budget, a stopped purge comes first, and a stopped retire is named, never finished
there; `wt new` runs none. What it retires and purges, and the guards:
test_worktrees_retention.py."""

from __future__ import annotations

import datetime
import importlib
import os
import threading
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import (
    EXPIRES,
    FakeLords,
    commit,
    expire,
    git,
    made,
    stopped_purge,
    stopped_retire,
)

if TYPE_CHECKING:
    import subprocess
    from collections.abc import Callable
    from pathlib import Path
    from types import ModuleType

NEW = ["--owner", "a fictional builder", "--expires", EXPIRES.isoformat()]


def clock(worktrees: ModuleType, monkeypatch: pytest.MonkeyPatch, readings: list[float]) -> None:
    """The step's clock reads `readings` one by one, then the last for ever."""

    def monotonic() -> float:
        return readings.pop(0) if len(readings) > 1 else readings[0]

    monkeypatch.setattr(worktrees, "time", SimpleNamespace(monotonic=monotonic), raising=False)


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

    assert worktrees.main(["tidy"]) == 0

    assert not os.path.lexists(retired / "pkg.retired")
    assert (retired / "a-due").is_dir()


# Spec: the orchestrator's ruling (29 Dec 2026): a `tidy` begins retires for 20 minutes, so it ends
# before the 40 minutes a background command here may run; what waits is counted for the next one.
def test_a_tidy_begins_no_retire_after_its_twenty_minutes(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    for package in ("a", "b", "c"):
        made(worktrees, shared, package)
        expire(shared, package)
    begins, last_try, over = 0.0, 20 * 60 - 1.0, 20 * 60.0
    clock(worktrees, monkeypatch, [begins, begins, last_try, over])

    assert worktrees.main(["tidy"]) == 0

    retired = shared.parent / ".local" / "wt-retired"
    assert [(retired / package).is_dir() for package in ("a", "b", "c")] == [True, True, False]
    assert "On the way: 1 more expired worktrees wait" in capsys.readouterr().out


# Spec: Sol's fix check (P1, 18 Nov 2026), Johannes's decision of 19 Nov: on the way, nothing
# touches a package whose owner renewed it after the expiry scan: its owner file is read again
# before its guards and right before the move.
@pytest.mark.parametrize("renewed_in", ["merged", "guarded"], ids=["after the scan", "in guards"])
def test_a_package_renewed_after_the_scan_is_not_touched_on_the_way(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    renewed_in: str,
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    tree = made(worktrees, shared)
    expire(shared, "pkg")
    real = getattr(worktrees, renewed_in)

    def renewing(*arguments: object, **options: object) -> object:
        renewal = f'owner = "a fictional builder"\nexpires = "{EXPIRES}"\n'
        (tree.parent / "pkg.owner.toml").write_text(renewal, encoding="utf-8")
        return real(*arguments, **options)

    monkeypatch.setattr(worktrees, renewed_in, renewing)

    assert worktrees.main(["tidy"]) == 0

    assert (tree / "notes.txt").is_file()
    assert not (shared.parent / ".local" / "wt-retired" / "pkg.retired").exists()
    assert f"pkg: expired and merged, kept: no longer expired: its owner file says {EXPIRES}" in (
        capsys.readouterr().out
    )


# Spec: Sol's rounds (P1, inherited, 18 Nov 2026), Johannes's decision of 19 Nov: the explicit
# resume of a stopped retire runs every guard a fresh retire runs, on the moved tree, before it
# moves anything beside it: its branch, its unlanded commits, its uncommitted changes.
@pytest.mark.parametrize(
    ("change", "refusal"),
    [
        (lambda moved: git(moved, "checkout", "-q", "-b", "another"), "no registered worktree"),
        (lambda moved: commit(moved, "work.txt", "fictional work\n"), "adds changes"),
        (lambda moved: (moved / "notes.txt").write_text("in progress\n"), "changes or untracked"),
    ],
    ids=["another branch", "unlanded commit", "uncommitted change"],
)
def test_a_resumed_retire_guards_the_moved_tree_before_it_moves_anything_beside(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    change: Callable[[Path], object],
    refusal: str,
) -> None:
    tree = stopped_retire(worktrees, shared, monkeypatch)
    change(shared.parent / ".local" / "wt-retired" / "pkg")

    with pytest.raises(worktrees.Refused, match=refusal):
        worktrees.retire(shared, "pkg", act=True)

    assert (tree.parent / "pkg.owner.toml").is_file()


# Spec: the orchestrator's contract and decision (19 Nov 2026): `wt new` gives its caller the tree
# whatever housekeeping runs, and runs none itself; two at the same time both get their trees while
# a `tidy` holds the lock. On 19 Nov one retire on a `wt new`'s way took 14 min and each `wt new`
# behind it waited.
def test_a_new_makes_its_tree_while_a_tidy_holds_the_lock(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    monkeypatch.setattr(worktrees, "LOCK_WAIT_SECONDS", 10)
    made(worktrees, shared, "old")
    expire(shared, "old")
    in_a_retire, released = threading.Event(), threading.Event()

    def lords_slow_on_old(
        command: list[str], **options: object
    ) -> subprocess.CompletedProcess[str]:
        if command[command.index("--place") + 1].endswith("old"):
            in_a_retire.set()
            released.wait(60)
        return FakeLords()(command, **options)

    monkeypatch.setattr(importlib.import_module("worktree_lords"), "capture", lords_slow_on_old)
    codes: dict[str, int] = {}

    def step(package: str, *command: str) -> threading.Thread:
        thread = threading.Thread(
            target=lambda: codes.update({package: worktrees.main(list(command))})
        )
        thread.start()
        return thread

    first = step("tidy", "tidy")
    assert in_a_retire.wait(30)
    try:
        for thread in [step("c", "new", "c", *NEW), step("d", "new", "d", *NEW)]:
            thread.join(30)
        assert (codes.get("c"), codes.get("d")) == (0, 0)
        assert (shared.parent / ".local" / "wt" / "c" / "notes.txt").is_file()
        assert (shared.parent / ".local" / "wt" / "d" / "notes.txt").is_file()
        assert first.is_alive()  # the `tidy` still runs
    finally:
        released.set()
        first.join(60)
