# ruff: noqa: T201
"""A held job as the fleet answers for it (session.py): its state, its confirmed end and its
results, each call within a limit of its own."""

from __future__ import annotations

import json
import subprocess
import time
from typing import TYPE_CHECKING, Final

from gate_runner import fleet
from gate_runner.common import COORDINATOR_UNREACHABLE, GateError

from . import SandboxError

if TYPE_CHECKING:
    from .run_folder import Run

# A fleet call's own bounds: a question or a cancel, and the fetch of a job's results.
CALL_SECONDS: Final = 60
RESULTS_SECONDS: Final = 300
# A job's states that are its end (`fleet status`).
ENDED_STATES: Final = frozenset({"done", "failed", "cancelled"})
# What the fleet answers about a job it never got, with exit 1.
UNKNOWN_JOB: Final = "no job "
# A cancelled job's end.
DOWN_SECONDS: Final = 300


def fleet_call(
    cli: str, *arguments: str, seconds: float = CALL_SECONDS
) -> subprocess.CompletedProcess[str]:
    """One bounded fleet call; without an answer in time it ends as an unreachable coordinator's."""
    try:
        return fleet.call(cli, *arguments, timeout=seconds)
    except subprocess.TimeoutExpired:
        said = f"no answer within {seconds:g} s"
        return subprocess.CompletedProcess(arguments, COORDINATOR_UNREACHABLE, "", said)


def fleet_state(cli: str, job_id: str) -> str | None:
    """The job's state; None when the fleet has no such job, as when its submission never
    arrived. An answer that can't be read is an error, never "no job"."""
    answer = fleet_call(cli, "status", job_id, "--json")
    try:
        if answer.returncode == 0:
            return str(json.loads(answer.stdout)["state"])
    except (ValueError, KeyError, TypeError) as error:
        message = f"`fleet status {job_id}` gave no answer to read ({type(error).__name__})"
        raise SandboxError(message) from error
    said = (answer.stderr or answer.stdout).strip()
    if answer.returncode == 1 and said.startswith(UNKNOWN_JOB):
        return None
    message = f"`fleet status {job_id}` failed (exit {answer.returncode}): {said}"
    raise SandboxError(message)


def ended_job(cli: str, job_id: str) -> str:
    """The job cancelled, if it still runs, and its end state, once the fleet confirms its end."""
    fleet_call(cli, "cancel", job_id)
    try:
        if fleet_state(cli, job_id) is None:
            return "never submitted"
        return fleet.wait(cli, job_id, time.monotonic() + DOWN_SECONDS)["state"]
    except (SandboxError, GateError) as error:
        message = f"the fleet did not confirm that {job_id} ended ({error}): it may still wait or "
        message += "run; `just sandbox down` with this run asks again"
        raise SandboxError(message) from error


def copy_results(cli: str, job_id: str, run: Run) -> None:
    to = str(run.folder / "job")
    answer = fleet_call(cli, "results", job_id, "--to", to, seconds=RESULTS_SECONDS)
    if answer.returncode != 0:
        print(f"{job_id}'s results were not copied: {answer.stderr.strip()}", flush=True)
