"""How a process tree is stopped (scripts/process_tree.py): on POSIX asked first, then
killed; on Windows only once it is in a job of its own. Stand-ins only."""

from __future__ import annotations

import importlib
import sys
import time
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from pathlib import Path

KILLED: Final = 9
"""SIGKILL's number on Linux and macOS; Windows has no such signal."""
GRACE_SECONDS: Final = 3
"""The stop's grace here: far above a stand-in's end on SIGTERM, short for the one that stays."""
# A service that handles SIGTERM: it says so, and then ends (`ends`) or runs on (`stays`). It
# writes with os.write, not print: a SIGTERM that lands while print("ready") still holds stdout
# runs the handler there, and the handler's own print fails ("reentrant call", 7 and 8 Dec).
TERM_HANDLING: Final = """
import os, signal, sys, time
def asked(*_):
    os.write(1, b"term\\n")
    if sys.argv[1] == "ends":
        sys.exit(0)
signal.signal(signal.SIGTERM, asked)
os.write(1, b"ready\\n")
time.sleep(60)
"""


# Spec: the orchestrator e0d1188f, 3 Dec 2026 (process-tree-stop): on POSIX a stop sends SIGTERM
# to the command's session, waits a short named grace, and only then kills what is left, as
# Docker and systemd stop a service; a service's own polite stop runs as before, and one that
# ends at once is not held for the grace (on the fleet it sat out the whole grace, 3 Dec).
@pytest.mark.skipif(sys.platform == "win32", reason="Windows terminates the tree's job")
@pytest.mark.parametrize(("behaviour", "exit_code"), [("ends", 0), ("stays", -KILLED)])
def test_a_stopped_tree_is_asked_to_end_before_it_is_killed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, behaviour: str, exit_code: int
) -> None:
    processes = importlib.import_module("process_tree")  # scripts/, as conftest puts it
    monkeypatch.setattr(processes, "STOP_GRACE_SECONDS", GRACE_SECONDS)
    tree = processes.ProcessTree([sys.executable, "-c", TERM_HANDLING, behaviour], tmp_path)
    try:
        with tree.process.stdout as output:
            assert output.readline() == b"ready\n"

            started = time.monotonic()
            tree.stop()
            stopped = time.monotonic() - started

            assert output.read() == b"term\n"
    except BaseException:
        tree.kill()  # a failed check leaves no child for a later test's ResourceWarning
        tree.wait()
        raise
    assert tree.wait() == exit_code
    assert (stopped < GRACE_SECONDS) == (behaviour == "ends"), f"stopped in {stopped:.2f} s"


# Spec: Sol S1 on process-tree-stop (3 Dec 2026): on Windows a command that cannot join a job of
# its own never runs, since what it would start could not be stopped with it.
@pytest.mark.skipif(sys.platform != "win32", reason="a POSIX session needs no job")
def test_a_command_that_cannot_join_a_job_never_runs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    processes = importlib.import_module("process_tree")  # scripts/, as conftest puts it
    monkeypatch.setattr(processes, "_windows_join_new_job", lambda _pid: None)
    ran = tmp_path / "ran"

    with pytest.raises(OSError, match="job of its own"):
        processes.ProcessTree([sys.executable, "-c", f"open({str(ran)!r}, 'w')"], tmp_path)

    assert not ran.exists()
