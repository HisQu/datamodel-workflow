"""`just wt`'s housekeeping on a step's way (scripts/worktrees.py `on_the_way`): each part begins
tries only within its budget, a stopped purge comes first, and a stopped retire is named, never
finished there. What it retires and purges, and the guards: test_worktrees_retention.py."""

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

    assert worktrees.main(["new", "c", *NEW]) == 0

    assert (tree / "notes.txt").is_file()
    assert not (shared.parent / ".local" / "wt-retired" / "pkg.retired").exists()
    assert f"pkg: expired and merged, kept: no longer expired: its owner file says {EXPIRES}" in (
        capsys.readouterr().out
    )


# Spec: Sol's fix check (P1, 18 Nov 2026), Johannes's decision of 19 Nov: an expired package whose
# retire stopped part way, its tree still in .local/wt, is only named on the way, with the command
# that shows what is left; its tree stays and its mark stays `retiring`.
def test_an_expired_package_whose_retire_stopped_is_only_named_on_the_way(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    tree = made(worktrees, shared)
    expire(shared, "pkg")
    retired = shared.parent / ".local" / "wt-retired"
    retired.mkdir()
    worktrees.write_mark(retired / "pkg.retired", worktrees.Stage.RETIRING, worktrees.today())

    assert worktrees.main(["new", "c", *NEW]) == 0

    assert (tree / "notes.txt").is_file()
    assert (retired / "pkg.retired").read_text(encoding="utf-8").startswith("retiring ")
    assert "pkg: expired and merged, kept: its retire stopped part way; `just wt retire pkg`" in (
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


# Spec: the orchestrator's contract (19 Nov 2026): `wt new` gives its caller the tree whatever
# housekeeping is due, and a second `wt new` at the same time is never behind, or refused because
# of, another request's housekeeping; that housekeeping skips while another holds its lock. On
# 19 Nov one retire on a `wt new`'s way took 14 min and each `wt new` behind it waited.
def test_a_new_returns_while_another_requests_housekeeping_still_runs(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    monkeypatch.setattr(worktrees, "LOCK_WAIT_SECONDS", 10)
    # As in its own process: the housekeeping a step starts runs `tidy` (here in a thread).
    monkeypatch.setattr(worktrees, "start_housekeeping", lambda _r: worktrees.main(["tidy"]))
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

    def step(package: str) -> threading.Thread:
        thread = threading.Thread(
            target=lambda: codes.update({package: worktrees.main(["new", package, *NEW])})
        )
        thread.start()
        return thread

    first = step("a")
    assert in_a_retire.wait(30)
    try:
        for thread in [step("c"), step("d")]:
            thread.join(30)
        assert (codes.get("c"), codes.get("d")) == (0, 0)
        assert (shared.parent / ".local" / "wt" / "c" / "notes.txt").is_file()
        assert (shared.parent / ".local" / "wt" / "d" / "notes.txt").is_file()
        # c's and d's steps ran their housekeeping too, and returned: it skipped, not waited.
        assert first.is_alive()  # the housekeeping of a's step still runs
    finally:
        released.set()
        first.join(60)
