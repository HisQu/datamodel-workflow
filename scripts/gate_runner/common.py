# ruff: noqa: T201, S101
"""Shared gate settings and command execution."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[2]
SNAPSHOT_FOLDER: Final = Path(".local") / "gate"
KEPT_FOLDER: Final = Path(".local") / "gate-kept"
TRACKED_FILES: Final = ".gate-tracked-files"
OWNER_LABEL: Final = "dmw.owner=gate"
MONGO_CONTAINER: Final = "dmw-gate-mongo"
# `just check` without the server tests: the gate runs those once, against the databases.
CHECK_RECIPE: Final = "check-except-server-tests"
EXCHANGE_PROJECT: Final = "dmw-gate-exchange"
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
EXCHANGE_OVERRIDE: Final = f"""services:
  qlever:
    labels: {{dmw.owner: gate}}
    mem_limit: {MEMORY_LIMIT}
    cpus: {CPU_LIMIT}
  nrese:
    labels: {{dmw.owner: gate}}
    mem_limit: {MEMORY_LIMIT}
    cpus: {CPU_LIMIT}
"""


class GateError(Exception):
    """The gate failed, or could not run."""


def run(
    argv: list[str], cwd: Path, env: dict[str, str] | None = None, *, quiet: bool = False
) -> str:
    """Run a command, echo its output as it comes, return it; GateError on a non-zero exit."""
    if not quiet:
        print(f"\n$ {' '.join(argv)}", flush=True)
    if cwd.resolve().is_relative_to((ROOT / SNAPSHOT_FOLDER).resolve()):
        # The snapshot owns its environments; a host's no-sync flag must not leak in.
        env = dict(os.environ if env is None else env)
        env.pop("UV_NO_SYNC", None)
    process = subprocess.Popen(  # noqa: S603 - argv built here, no shell
        argv,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert process.stdout is not None
    lines: list[str] = []
    for line in process.stdout:
        lines.append(line)
        if not quiet:
            print(line, end="", flush=True)
    code = process.wait()
    if code != 0:
        message = f"`{' '.join(argv)}` failed (exit {code})."
        raise GateError(message)
    return "".join(lines)


def tool(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        message = f"{name} is not installed; the gate needs git, just, uv, node and docker."
        raise GateError(message)
    return found
