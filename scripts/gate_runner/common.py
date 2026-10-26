# ruff: noqa: S101
"""Shared gate settings and command execution."""

from __future__ import annotations

import codecs
import io
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Final, TextIO

ROOT: Final = Path(__file__).resolve().parents[2]
LOCAL_FOLDER: Final = Path(".local")
# Snapshot slots under LOCAL_FOLDER: `gate` for a lone gate, `gate-2` and on for gates beside it.
SNAPSHOT_SLOT: Final = re.compile(r"gate(?:-\d+)?")
# Inside a fleet job: snapshot slots in the host's DMW cache (scripts/fleet/README.md), so a
# host's installed packages outlive the job's own directory.
FLEET_SNAPSHOTS: Final = Path("~/fleet/cache/dmw-gate/gate-snapshots")
TRACKED_FILES: Final = ".gate-tracked-files"
OWNER_LABEL: Final = "dmw.owner=gate"
RUN_LABEL: Final = "dmw.gate-run"
STARTED_LABEL: Final = "dmw.gate-started"
# `just check` without the server tests: the gate runs those once, against the databases.
CHECK_RECIPE: Final = "check-except-server-tests"
MEMORY_LIMIT: Final = "2g"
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


def run(
    argv: list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
    *,
    quiet: bool = False,
    output: TextIO | None = None,
) -> str:
    """Run a command, echo its output as it comes (to `output`, else stdout), return it;
    GateError on a non-zero exit."""
    stream = sys.stdout if output is None else output
    if not quiet:
        print(f"\n$ {' '.join(argv)}", file=stream, flush=True)
    if in_snapshot(cwd):
        # The snapshot owns its environments; a host's no-sync flag must not leak in.
        env = dict(os.environ if env is None else env)
        env.pop("UV_NO_SYNC", None)
    process = subprocess.Popen(  # noqa: S603 - argv built here, no shell
        argv,
        cwd=cwd,
        env=env,
        # A fleet step on Windows has no valid stdin handle; the gate reads nothing from it.
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
    )
    assert process.stdout is not None
    # Echo what arrives, not whole lines: a line of test dots can take minutes to fill.
    decoder = io.IncrementalNewlineDecoder(UTF8_DECODER(errors="replace"), translate=True)
    parts: list[str] = []
    while chunk := os.read(process.stdout.fileno(), PIPE_CHUNK_BYTES):
        parts.append(text := decoder.decode(chunk))
        if not quiet:
            print(text, end="", file=stream, flush=True)
    parts.append(decoder.decode(b"", final=True))
    code = process.wait()
    if code != 0:
        message = f"`{' '.join(argv)}` failed (exit {code})."
        raise GateError(message)
    return "".join(parts)


def snapshot_slot(number: int) -> str:
    """The folder name of snapshot slot `number`, as SNAPSHOT_SLOT matches it."""
    return "gate" if number == 1 else f"gate-{number}"


def in_snapshot(path: Path) -> bool:
    resolved = path.resolve()
    for root in (ROOT / LOCAL_FOLDER, FLEET_SNAPSHOTS.expanduser()):
        parts = (
            resolved.relative_to(root.resolve()).parts
            if resolved.is_relative_to(root.resolve())
            else ()
        )
        if parts and SNAPSHOT_SLOT.fullmatch(parts[0]) is not None:
            return True
    return False


def tool(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        message = f"{name} is not installed; the gate needs git, just, uv, node and docker."
        raise GateError(message)
    return found
