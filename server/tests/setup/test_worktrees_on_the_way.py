"""`just wt`'s housekeeping on a step's way (scripts/worktrees.py `on_the_way`): bounded by a
time budget, a retire or purge that stopped part way first, finished by the next step. What it
retires and purges, and the guards: test_worktrees_retention.py."""

from __future__ import annotations

import datetime
import importlib
import os
from typing import TYPE_CHECKING

from tests.setup.worktree_support import EXPIRES, expire, made, stopped_retire

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

    import pytest


# Spec: the gate-tool-lanes brief (18 Nov 2026): `wt new` ends soon after its tree is made. On 17
# Nov each `wt new` tried all 147 expired worktrees on its way, each refused, 11 s apiece: 17 to
# 30 min. A step begins tries only within ON_THE_WAY_SECONDS, says how many wait, and a later
# step takes them.
def test_a_step_begins_no_try_on_its_way_after_its_budget(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    retired = shared.parent / ".local" / "wt-retired"
    due = worktrees.today() - datetime.timedelta(days=worktrees.RETENTION_DAYS)
    made(worktrees, shared, "a-gone")
    worktrees.retire(shared, "a-gone", act=True)
    worktrees.write_mark(retired / "a-gone.retired", worktrees.Stage.RETIRED, due)
    for package in ("b-done", "c-done"):
        made(worktrees, shared, package)
        expire(shared, package)
    new = ["--owner", "a fictional builder", "--expires", EXPIRES.isoformat()]
    monkeypatch.setattr(worktrees, "ON_THE_WAY_SECONDS", 0)

    assert worktrees.main(["new", "d", *new]) == 0

    assert (shared.parent / ".local" / "wt" / "d").is_dir()
    assert not os.path.lexists(retired / "b-done")
    assert (retired / "a-gone").is_dir()
    out = capsys.readouterr().out
    assert "On the way: 2 more expired worktrees wait" in out
    assert "On the way: 1 more retired packages wait" in out
    monkeypatch.setattr(worktrees, "ON_THE_WAY_SECONDS", 60)
    assert worktrees.main(["new", "e", *new]) == 0
    assert (retired / "b-done").is_dir()
    assert not os.path.lexists(retired / "a-gone")


# Spec: the brief (18 Nov 2026): a step stopped part way leaves nothing the tool can't finish
# itself. A retire that stopped (connector-self-update's, 4 Nov: its tree moved, its owner file
# and logs left in .local/wt for 14 days) is finished by the next step, as its one retire.
def test_the_next_step_finishes_a_retire_that_stopped_part_way(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(worktrees, "REPOSITORY", shared)
    tree = stopped_retire(worktrees, shared, monkeypatch)
    made(worktrees, shared, "b-done")
    expire(shared, "b-done")
    new_c = ["new", "c", "--owner", "a fictional builder", "--expires", EXPIRES.isoformat()]

    assert worktrees.main(new_c) == 0

    retired = shared.parent / ".local" / "wt-retired"
    assert (retired / "pkg.owner.toml").is_file()
    assert not os.path.lexists(tree.parent / "pkg.owner.toml")
    assert (retired / "pkg.retired").read_text(encoding="utf-8").startswith("retired ")
    assert (tree.parent / "b-done").is_dir()


# Spec: the brief (18 Nov 2026): within its budget a step reaches a retire or purge that stopped
# part way before any other package, and the others in no fixed order, so a package its guards
# keep doesn't spend every step's budget first.
def test_what_stopped_part_way_comes_first_on_a_steps_way(tmp_path: Path) -> None:
    marks = importlib.import_module("worktree_marks")
    stages = {"a": "retired", "b": "purging", "c": "retiring", "d": "retired"}
    for package, stage in stages.items():
        (tmp_path / f"{package}.retired").write_text(f"{stage} 2026-11-01\n", encoding="utf-8")
    (tmp_path / "e.retired").write_text("FICTIONAL\n", encoding="utf-8")

    found = [package for package, _ in marks.marked(tmp_path)]

    assert set(found[:2]) == {"b", "c"}
    assert sorted(found[2:]) == ["a", "d", "e"]
