"""A Docker command that runs past its deadline goes with every process it started, on Windows
as on POSIX (scripts/docker_command.py on scripts/process_tree.py). Stand-ins only; no Docker."""

from __future__ import annotations

import importlib
import os
import sys
import threading
import time
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from pathlib import Path

DEADLINE_SECONDS: Final = 5
"""Long enough for the stand-in to start both its descendants on a loaded host."""
HELD_SECONDS: Final = 5
"""How long the caller may be held past the deadline: the kill is at once, never a stop's grace
(process_tree.STOP_GRACE_SECONDS, 10). Before process-tree-stop, Windows held the caller until
the survivors ended (61 s on this PC, 3 Dec)."""
OUTLIVES_SECONDS: Final = 20
"""How long the test then waits for the descendants' end; each stand-in ends on its own after
60 s, so a survivor is seen and still cleans itself up, with nobody killing a process by its
number."""

# `docker` starting the `docker compose` plugin, which starts a process of its own: each level
# prints its depth and holds the output pipe until it is killed or its 60 s are up; none of
# them answers SIGTERM, so only a kill ends them in time.
STAND_IN: Final = """
import signal, subprocess, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
depth = int(sys.argv[1])
if depth:
    subprocess.Popen([sys.executable, __file__, str(depth - 1)], stdout=sys.stdout)
print(depth, flush=True)
time.sleep(60)
"""


# Spec: the orchestrator e0d1188f, 3 Dec 2026 (M7, process-tree-stop), from the P1 the
# docker-command package found: past its deadline, run_docker killed only docker.exe on Windows,
# and the compose plugin it started ran on, holding the caller until the plugin ended. Now the
# caller has its answer at the deadline, and the command and all it started are killed together
# on both systems, with no grace (orchestrator e0d1188f, Sol S3): the output pipe they all hold
# reaches its end.
def test_a_docker_command_past_its_deadline_leaves_no_process_behind(tmp_path: Path) -> None:
    docker_command = importlib.import_module("docker_command")  # scripts/, as conftest puts it
    script = tmp_path / "docker.py"
    script.write_text(STAND_IN, encoding="utf-8")
    reading, writing = os.pipe()
    output = os.fdopen(reading, "rb")
    started = time.monotonic()
    with os.fdopen(writing, "wb") as sink, pytest.raises(docker_command.DockerUnanswered):
        docker_command.run_docker(
            [sys.executable, str(script), "2"], seconds=DEADLINE_SECONDS, stdout=sink
        )
    held = time.monotonic() - started
    printed: list[bytes] = []
    reader = threading.Thread(target=lambda: printed.extend(output), daemon=True)
    reader.start()
    reader.join(OUTLIVES_SECONDS)
    survived = reader.is_alive()
    if not survived:
        output.close()  # a survivor's pipe stays with the reader until its 60 s are up

    assert sorted(line.strip() for line in printed) == [b"0", b"1", b"2"], "all three started"
    assert held < DEADLINE_SECONDS + HELD_SECONDS, f"the caller was held {held:.0f} s"
    assert not survived, "a process the command started outlived its deadline"
