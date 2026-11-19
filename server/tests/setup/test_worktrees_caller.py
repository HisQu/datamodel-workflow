"""`just wt new` as an agent runs it: through `just` and its `wt` recipe, its output piped, on
Windows inside a job object that allows no breakaway (an agent's shell command), with a
housekeeping stand-in that runs a minute in place of `on_the_way` (scripts/worktrees.py). The
recipe runs the tool as origin/v2 has it (scripts/worktree_launch.py), so this repository's
scripts are committed there in a fictional checkout. Fictional checkout and scripts only."""

from __future__ import annotations

import contextlib
import importlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.mongo_support import SCRIPTS
from tests.setup.worktree_support import EXPIRES, git

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

NEEDS_JUST: Final = pytest.mark.skipif(shutil.which("just") is None, reason="needs just")

STAND_IN: Final = """def on_the_way(repository):  # the stand-in: housekeeping that runs a minute
    import os as _os
    import time as _time
    local = repository.parent / ".local"
    (local / "stand-in.pid").write_text(str(_os.getpid()), encoding="utf-8")
    for beat in range(600):  # a heartbeat, so a test sees it run, not only start
        (local / "stand-in.beat").write_text(str(beat), encoding="utf-8")
        _time.sleep(0.1)


"""


def beat(local: Path) -> int:
    """The stand-in's last heartbeat, or -1 before its first."""
    try:
        return int((local / "stand-in.beat").read_text(encoding="utf-8") or -1)
    except (OSError, ValueError):
        return -1


@pytest.fixture
def origin_tool(shared: Path) -> Path:
    """`shared` with this repository's scripts, the stand-in in place, and its `wt` recipes,
    committed at its origin/v2; the `.local` folder beside it."""
    shutil.copytree(SCRIPTS, shared / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    script = shared / "scripts" / "worktrees.py"
    main = 'if __name__ == "__main__":'
    script.write_text(script.read_text(encoding="utf-8").replace(main, STAND_IN + main), "utf-8")
    justfile = (SCRIPTS.parent / "justfile").read_text(encoding="utf-8").splitlines()
    settings = [line for line in justfile if line.startswith(("set shell", "set windows-shell"))]
    first = next(n for n, line in enumerate(justfile) if line.startswith("# A package worktree"))
    last = next(n for n, line in enumerate(justfile) if line.startswith("# Start the cloud CI"))
    (shared / "justfile").write_text("\n".join([*settings, *justfile[first:last]]) + "\n")
    git(shared, "add", "scripts", "justfile")
    git(shared, "commit", "--quiet", "-m", "the worktree tool")
    git(shared, "update-ref", "refs/remotes/origin/v2", "HEAD")
    return shared.parent / ".local"


@pytest.fixture
def wt_new(shared: Path, origin_tool: Path) -> Iterator[tuple[int, str, float]]:
    """`just wt new pkg` run as an agent runs it: its exit code, what it printed and how long it
    took; the stand-in and the caller's job are stopped afterwards."""
    argv = ["just", "wt", "new", "pkg", "--owner", "a fictional builder", "--expires", f"{EXPIRES}"]
    temp = shared.parent / "temp"  # the tool's copies of origin/v2 go here, not the PC's
    temp.mkdir()
    environment = {**os.environ, "TEMP": str(temp), "TMP": str(temp), "TMPDIR": str(temp)}
    caller = importlib.import_module("gate_runner.process_tree").ProcessTree(
        [shutil.which("just") or "just", *argv[1:]], shared, environment
    )
    began = time.monotonic()
    try:
        # On Windows the caller runs in a job of its own, which allows no breakaway.
        assert sys.platform != "win32" or caller._job is not None  # noqa: SLF001
        output, _ = caller.process.communicate(timeout=30)
        yield caller.process.returncode, output.decode(errors="replace"), time.monotonic() - began
    finally:
        caller.stop()
        if (origin_tool / "stand-in.pid").is_file():
            with contextlib.suppress(OSError, ValueError):
                os.kill(int((origin_tool / "stand-in.pid").read_text("utf-8")), signal.SIGTERM)
        with contextlib.suppress(subprocess.TimeoutExpired):
            caller.process.wait(10)


# Spec: the orchestrator's contract (19 Nov 2026): `just wt new <package>` returns to its caller
# within about a minute, also when its output is piped and when it is called from an agent's shell
# whose job allows no breakaway; its housekeeping runs on.
@NEEDS_JUST
def test_wt_new_returns_while_its_housekeeping_runs_on(
    origin_tool: Path, wt_new: tuple[int, str, float]
) -> None:
    code, output, took = wt_new
    beats: set[int] = set()
    deadline = time.monotonic() + 10
    while len(beats) < 2 and time.monotonic() < deadline:  # once its Python has started
        beats.add(beat(origin_tool))
        beats.discard(-1)
        time.sleep(0.05)

    assert code == 0, output
    assert took < 30
    assert (origin_tool / "wt" / "pkg" / "notes.txt").is_file()
    assert len(beats) == 2  # it beat on after the caller had returned


# Spec: the orchestrator's brief (19 Nov 2026): `just wt` run in a checkout whose scripts are behind
# origin/v2 never runs that old copy. On 19 Nov 14:27 a `wt new` in the shared docs checkout ran
# its scripts of 7 Nov, which did the housekeeping in the caller, and did not return.
@NEEDS_JUST
def test_wt_new_in_a_checkout_behind_origin_runs_origins_tool(
    shared: Path, origin_tool: Path, request: pytest.FixtureRequest
) -> None:
    stale = "import sys\nprint('the tool of 7 Nov')\nsys.exit(3)\n"
    (shared / "scripts" / "worktrees.py").write_text(stale, encoding="utf-8")

    code, output, _took = request.getfixturevalue("wt_new")  # runs once the checkout is behind

    assert code == 0, output
    assert "the tool of 7 Nov" not in output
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
