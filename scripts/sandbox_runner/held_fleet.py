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
# What the fleet answers about a job it doesn't have, with exit 1; and what a run says of it then.
UNKNOWN_JOB: Final = "no job "
NOT_KNOWN: Final = (
    "not known to the fleet; if its submission was still on its way, ask `just sandbox down` again"
)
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


def confirmed_end(cli: str, job_id: str, seconds: float) -> str:
    """The state the job ended in, within `seconds`; a GateError without one. The fleet's wait also
    answers for a job that still runs, when its host has not confirmed its stop: that is no end."""
    state = fleet.wait(cli, job_id, time.monotonic() + seconds)["state"]
    if state not in ENDED_STATES:
        message = f"it is {state}, its stop not confirmed"
        raise GateError(message)
    return state


def ended_job(cli: str, job_id: str) -> str:
    """The job cancelled, if it still runs, and its end state, once the fleet confirms its end;
    NOT_KNOWN when the fleet has no such job."""
    fleet_call(cli, "cancel", job_id)
    try:
        if fleet_state(cli, job_id) is None:
            return NOT_KNOWN
        return confirmed_end(cli, job_id, DOWN_SECONDS)
    except (SandboxError, GateError) as error:
        message = f"the fleet did not confirm that {job_id} ended ({error}): it may still wait or "
        message += "run; `just sandbox down` with this run asks again"
        raise SandboxError(message) from error


def copy_results(cli: str, job_id: str, run: Run) -> None:
    to = str(run.folder / "job")
    answer = fleet_call(cli, "results", job_id, "--to", to, seconds=RESULTS_SECONDS)
    if answer.returncode != 0:
        print(f"{job_id}'s results were not copied: {answer.stderr.strip()}", flush=True)
