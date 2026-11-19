"""`just wt new` as an agent runs it: through `just` and the recipe's Python, its output piped, on
Windows inside a job object that allows no breakaway (an agent's shell command), with a
housekeeping stand-in that runs a minute in place of `on_the_way` (scripts/worktrees.py). The
caller must return while that housekeeping still runs. Fictional checkout and scripts only."""

from __future__ import annotations

import contextlib
import importlib
import os
import shutil
import signal
import subprocess
import sys
import time
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.mongo_support import SCRIPTS
from tests.setup.worktree_support import EXPIRES

if TYPE_CHECKING:
    from pathlib import Path

JUST: Final = shutil.which("just")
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


def tool_in(checkout: Path) -> None:
    """This repository's scripts and its `wt` recipes in `checkout`, the stand-in in place."""
    shutil.copytree(SCRIPTS, checkout / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    script = checkout / "scripts" / "worktrees.py"
    text = script.read_text(encoding="utf-8")
    main = 'if __name__ == "__main__":'
    script.write_text(text.replace(main, STAND_IN + main), encoding="utf-8")
    justfile = (SCRIPTS.parent / "justfile").read_text(encoding="utf-8").splitlines()
    settings = [line for line in justfile if line.startswith(("set shell", "set windows-shell"))]
    first = next(n for n, line in enumerate(justfile) if line.startswith("# A package worktree"))
    last = next(n for n, line in enumerate(justfile) if line.startswith("# Start the cloud CI"))
    (checkout / "justfile").write_text("\n".join([*settings, *justfile[first:last]]) + "\n")


# Spec: the orchestrator's contract (19 Nov 2026): `just wt new <package>` returns to its caller
# within about a minute, also when its output is piped and when it is called from an agent's shell
# whose job allows no breakaway; its housekeeping runs on. On 19 Nov 14:27 a `wt new` from the
# shared checkout, whose scripts still ran the housekeeping in the caller, did not return.
@pytest.mark.skipif(JUST is None, reason="needs just")
def test_wt_new_returns_while_its_housekeeping_runs_on(shared: Path) -> None:
    assert JUST is not None
    tool_in(shared)
    local = shared.parent / ".local"
    argv = [JUST, "wt", "new", "pkg", "--owner", "a fictional builder", "--expires", f"{EXPIRES}"]
    caller = importlib.import_module("gate_runner.process_tree").ProcessTree(argv, shared, None)
    began = time.monotonic()
    try:
        # On Windows the caller runs in a job of its own, which allows no breakaway.
        assert sys.platform != "win32" or caller._job is not None  # noqa: SLF001
        output, _ = caller.process.communicate(timeout=30)
        returned = time.monotonic() - began
        for _ in range(100):  # the stand-in beats once its Python has started
            if beat(local) >= 0:
                break
            time.sleep(0.1)
        first = beat(local)
        time.sleep(1)

        assert caller.process.returncode == 0, output.decode(errors="replace")
        assert returned < 30
        assert (local / "wt" / "pkg" / "notes.txt").is_file()
        assert beat(local) > first >= 0  # still running after the caller returned
    finally:
        caller.stop()
        if (local / "stand-in.pid").is_file():
            with contextlib.suppress(OSError):
                os.kill(int((local / "stand-in.pid").read_text(encoding="utf-8")), signal.SIGTERM)
        with contextlib.suppress(subprocess.TimeoutExpired):
            caller.process.wait(10)
