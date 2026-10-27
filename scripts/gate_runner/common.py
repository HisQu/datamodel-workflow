# ruff: noqa: S101
"""Shared gate settings and command execution."""

from __future__ import annotations

import codecs
import io
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final, TextIO

from .process_tree import ProcessTree

if TYPE_CHECKING:
    from .phases import Phase

ROOT: Final = Path(__file__).resolve().parents[2]
LOCAL_FOLDER: Final = Path(".local")
TRACKED_FILES: Final = ".gate-tracked-files"
OWNER_LABEL: Final = "dmw.owner=gate"
RUN_LABEL: Final = "dmw.gate-run"
STARTED_LABEL: Final = "dmw.gate-started"
# `just check` without the server tests: the gate runs those once, against the databases.
CHECK_RECIPE: Final = "check-except-server-tests"
MEMORY_LIMIT: Final = "2g"
MONGOD_MEMORY_LIMIT: Final = "5g"
"""mongod's data, index and capped oplog live in its memory (tmpfs): 2g was too little once it
ran as mongot's replica set (dmw-gate-56d1202c, OOM-killed, 27 Oct 2026), and 3g once the
RG saved-run seeds loaded for real (dmw-gate-44118b1d: 423 MiB to 3 GiB within a minute of
the first tests, then OOM-killed, 27 Oct 2026). Why the suite needs this much is a follow-up:
the test databases are dropped at teardown, so the peak is concurrent seeding, not leftovers."""
MONGOD_WIRED_TIGER_CACHE_GB: Final = "1"
"""WiredTiger's cache, fixed so it does not grow with the limit; tmpfs data needs the rest."""
CPU_LIMIT: Final = "2"
READY_TIMEOUT_SECONDS: Final = 240
# Explicit opt-in exclusions: these stacks are not started by this gate.
OPT_IN_EXCLUSIONS: Final = {
    "tests/data/knowledge/test_real_researchspace.py": "requires the owned ResearchSpace stack",
    "tests/api/routes/test_companion_sign_in_live.py": "requires the owned Hydra sign-in stack",
    "tests/mvp3/test_round_trip.py": "requires the stack `just rs-up` starts (MVP 3 round trip)",
}
EXCHANGE_TEST: Final = "tests/data/knowledge/test_real_exchange.py"
OUTCOME_REPORT: Final = ".gate-outcomes.xml"
# The static checks run beside the server tests and write their output here.
STATIC_CHECKS_LOG: Final = ".gate-static-checks.log"
UTF8_DECODER: Final = codecs.getincrementaldecoder("utf-8")
PIPE_CHUNK_BYTES: Final = 65536


class GateError(Exception):
    """The gate failed, or could not run."""


def run(  # noqa: PLR0913 - the one way the gate runs a command
    argv: list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
    *,
    quiet: bool = False,
    output: TextIO | None = None,
    phase: Phase | None = None,
) -> str:
    """Run a command, echo its output as it comes (to `output`, else stdout), return it;
    GateError on a non-zero exit. The CPU seconds of the command and all it starts count
    for `phase`, which can stop them while they run."""
    stream = sys.stdout if output is None else output
    if not quiet:
        print(f"\n$ {' '.join(argv)}", file=stream, flush=True)
    tree = ProcessTree(argv, cwd, env)
    if phase is not None:
        phase.attach(tree)
    stdout = tree.process.stdout
    assert stdout is not None
    # Echo what arrives, not whole lines: a line of test dots can take minutes to fill.
    decoder = io.IncrementalNewlineDecoder(UTF8_DECODER(errors="replace"), translate=True)
    parts: list[str] = []
    try:
        while chunk := os.read(stdout.fileno(), PIPE_CHUNK_BYTES):
            parts.append(text := decoder.decode(chunk))
            if not quiet:
                print(text, end="", file=stream, flush=True)
        parts.append(decoder.decode(b"", final=True))
        code = tree.wait()
    except BaseException:
        # Interrupted: nothing it started may outlive the gate.
        tree.stop()
        raise
    finally:
        stdout.close()
        if phase is not None:
            phase.ended(tree)
    if code != 0:
        message = f"`{' '.join(argv)}` failed (exit {code})."
        raise GateError(message)
    return "".join(parts)


def capture(
    argv: list[str], *, cwd: Path | None = None, timeout: float | None = None
) -> subprocess.CompletedProcess[str]:
    """Run a command quietly and return its outcome, whatever its exit code."""
    return subprocess.run(  # noqa: S603 - argv built here, no shell
        argv,
        cwd=cwd,
        # A fleet step on Windows has no valid stdin handle; the gate reads nothing from it.
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def snapshot_slot(number: int) -> str:
    """The folder name of snapshot slot `number`: `gate` for a lone gate, `gate-2` and on for
    gates beside it."""
    return "gate" if number == 1 else f"gate-{number}"


def tool(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        message = f"{name} is not installed; the gate needs git, just, uv, node and docker."
        raise GateError(message)
    return found
