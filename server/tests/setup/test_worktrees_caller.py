"""`just wt new` as an agent runs it: through `just` and its `wt` recipe, its output piped. The
recipe runs the tool as origin/v2 has it (scripts/worktree_launch.py), so this repository's
scripts are committed there in a fictional checkout. Fictional checkout and scripts only."""

from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import tempfile
import time
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.mongo_support import SCRIPTS
from tests.setup.worktree_support import EXPIRES, git

if TYPE_CHECKING:
    from pathlib import Path

NEEDS_JUST: Final = pytest.mark.skipif(shutil.which("just") is None, reason="needs just")


@pytest.fixture
def origin_tool(shared: Path) -> Path:
    """`shared` with this repository's scripts and its `wt` recipes, committed at its origin/v2;
    the `.local` folder beside it."""
    shutil.copytree(SCRIPTS, shared / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    justfile = (SCRIPTS.parent / "justfile").read_text(encoding="utf-8").splitlines()
    settings = [line for line in justfile if line.startswith(("set shell", "set windows-shell"))]
    first = next(n for n, line in enumerate(justfile) if line.startswith("# A package worktree"))
    last = next(n for n, line in enumerate(justfile) if line.startswith("# Start the cloud CI"))
    (shared / "justfile").write_text("\n".join([*settings, *justfile[first:last]]) + "\n")
    git(shared, "add", "scripts", "justfile")
    git(shared, "commit", "--quiet", "-m", "the worktree tool")
    git(shared, "update-ref", "refs/remotes/origin/v2", "HEAD")
    return shared.parent / ".local"


def wt_new(shared: Path) -> subprocess.CompletedProcess[str]:
    """`just wt new pkg` run as an agent runs it, its output piped."""
    temp = shared.parent / "temp"  # the tool's copies of origin/v2 go here, not the PC's
    temp.mkdir()
    environment = {**os.environ, "TEMP": str(temp), "TMP": str(temp), "TMPDIR": str(temp)}
    argv = ["wt", "new", "pkg", "--owner", "a fictional builder", "--expires", f"{EXPIRES}"]
    return subprocess.run(  # noqa: S603 - fixed argv
        [shutil.which("just") or "just", *argv],
        cwd=shared,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


# Spec: the orchestrator's brief (19 Nov 2026): `just wt` run in a checkout whose scripts are behind
# origin/v2 never runs that old copy. On 19 Nov 14:27 a `wt new` in the shared docs checkout ran
# its scripts of 7 Nov, which did the housekeeping in the caller, and did not return.
@NEEDS_JUST
def test_wt_new_in_a_checkout_behind_origin_runs_origins_tool(
    shared: Path, origin_tool: Path
) -> None:
    stale = "import sys\nprint('the tool of 7 Nov')\nsys.exit(3)\n"
    (shared / "scripts" / "worktrees.py").write_text(stale, encoding="utf-8")

    ran = wt_new(shared)

    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert "the tool of 7 Nov" not in ran.stdout
    assert (origin_tool / "wt" / "pkg" / "notes.txt").is_file()


# Spec: Sol's round 2 on the launcher (19 Nov 2026): the version run is the scripts of origin/v2's
# one commit, under that tree's name; a version unused for a day goes, a recent one stays (one a
# launch has chosen is touched under the same lock before anything is removed).
@pytest.mark.usefixtures("origin_tool")
def test_the_launcher_takes_origins_scripts_and_removes_only_versions_unused_for_a_day(
    shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    launch = importlib.import_module("worktree_launch")
    temp = shared.parent / "temp"
    versions = temp / "dmw-wt-tool"
    versions.mkdir(parents=True)
    monkeypatch.setattr(tempfile, "tempdir", str(temp))
    monkeypatch.chdir(shared)
    (versions / "unused").mkdir()
    (versions / "recent").mkdir()
    two_days_ago = time.time() - 2 * 24 * 3600
    os.utime(versions / "unused", (two_days_ago, two_days_ago))

    scripts = launch.tool()

    assert scripts.parent.name == git(shared, "rev-parse", "origin/v2:scripts").strip()
    taken = (scripts / "worktree_launch.py").read_text(encoding="utf-8").splitlines()
    assert taken == (shared / "scripts" / "worktree_launch.py").read_text("utf-8").splitlines()
    assert not (versions / "unused").exists()
    assert (versions / "recent").is_dir()
