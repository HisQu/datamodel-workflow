# ruff: noqa: T201
"""The gate as a job on the fleet (OWL-RS's fleet-scheduler), through its CLI.

`just gate` submits the committed HEAD as one job, built here from a target below, never from a
hand-written job file. The job runs this same gate on its host (`--local --fleet-job`) and writes
its output to the job's results; this side waits, reads them back and ends with the gate's own
summary line. Without a fleet CLI, or when its coordinator can't be reached, the caller runs the
gate here instead and says so; a job the fleet holds back (a host's RAM guard, a busy queue) is
waited for, never run around."""

from __future__ import annotations

import contextlib
import io
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final, TextIO, override

from .common import GateError, capture

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

# The fleet CLI: `FLEET_CLI`, else `fleet` on PATH (fleet-scheduler/skills/fleet-jobs/SKILL.md).
CLI_VARIABLE: Final = "FLEET_CLI"
# The CLI's exit status when it can't reach the coordinator; during `wait` it means "wait again".
COORDINATOR_UNREACHABLE: Final = 4
# DMW's jobs stay at or below 550, after OWL-RS's (the fleet's owner, 26 Oct 2026).
PRIORITY: Final = 540
PRIORITY_REASON: Final = "DMW's gate before a push (`just gate`); DMW stays at or below 550"
GROUP: Final = "dmw"
# Inside a job: snapshot slots in the host's DMW cache (scripts/fleet/README.md), so installed
# packages outlive the job's own directory, which the fleet removes when the job ends.
HOST_SNAPSHOTS: Final = Path("~/fleet/cache/dmw-gate/gate-snapshots")
# The job's output, under $FLEET_OUT; the waiting side prints its summary line.
LOG_NAME: Final = "gate.log"
SUMMARY_PREFIX: Final = "GATE "
# How often the waiting side says why the job still waits.
WAIT_SLICE_SECONDS: Final = 300
RETRY_SECONDS: Final = 15
LINUX_STEP: Final = 'eval "$(sh scripts/fleet/install-toolchain.sh env)" && exec python "$@"'


@dataclass(frozen=True, slots=True)
class Target:
    """Where a fleet gate runs: the job kind, what it asks of its host, and what it runs there."""

    kind: str
    where: str
    cores: int
    ram_gb: int
    est_min: int
    # Added to the requirements the kind already sets (tables merge key by key).
    requires: Mapping[str, object] = field(default_factory=dict)
    gate_options: tuple[str, ...] = ()
    # Hosts the fleet should try first, best first.
    prefer: tuple[str, ...] = ()
    linux: bool = True


TARGETS: Final = {
    # Only this PC has the capability dmw.gate-local requires; it is the host `just gate` runs on.
    "this-pc": Target(
        kind="dmw.gate-local",
        where="this PC",
        cores=8,
        ram_gb=10,
        est_min=30,
        linux=sys.platform != "win32",
    ),
    # A Linux test host with Docker (office-pc). NRESE is deferred: its test runs only where its
    # image already is, and the summary names it as a host constraint where it is not.
    "docker-host": Target(
        kind="dmw.gate",
        where="a Linux test host with Docker",
        cores=8,
        ram_gb=10,
        est_min=30,
        requires={"has": ["docker"], "os": "linux"},
        gate_options=("--exchange-if-built",),
    ),
    # Any Linux test host: the checks that need no database. The WSL hosts first: office-pc and
    # phuoc-yu are OWL-RS's timing hosts (Johannes, 26 Oct 2026). The connector's tests install
    # GTA over SSH from the private HisQu/GTA repo, so a host without that access fails them
    # (gamergrill, 26 Oct 2026); no fleet capability names that access yet.
    "linux": Target(
        kind="dmw.gate",
        where="a Linux test host, database-free checks only",
        cores=4,
        ram_gb=6,
        est_min=15,
        requires={"os": "linux"},
        gate_options=("--static-only",),
        prefer=("khaleesi-wsl", "gamergrill"),
    ),
}


def fleet_cli() -> str | None:
    return os.environ.get(CLI_VARIABLE) or shutil.which("fleet")


def job(
    target_name: str, commit: str, checkout: Path, gate_options: list[str], workers: int | None
) -> dict[str, object]:
    """The fleet job that runs the gate on `commit` of `checkout`, on the target's host. Without
    a worker count, the gate uses as many workers as the job asks cores."""
    target = TARGETS[target_name]
    argv = ["scripts/gate.py", "--local", "--fleet-job", *target.gate_options, *gate_options]
    argv += ["--workers", str(workers or target.cores)]
    step = ["sh", "-c", LINUX_STEP, "gate", *argv] if target.linux else ["python", *argv]
    spec: dict[str, object] = {
        "id": f"dmw-gate-{target_name}-{commit[:8]}-{secrets.token_hex(2)}",
        "group": GROUP,
        "kind": target.kind,
        "priority": PRIORITY,
        "priority_reason": PRIORITY_REASON,
        "est_min": target.est_min,
        "steps": [step],
        "requires": {**target.requires, "cores": target.cores, "ram_gb": target.ram_gb},
        "inputs": [{"name": "checkout", "source": {"git": checkout.as_posix(), "rev": commit}}],
    }
    if target.prefer:
        spec["prefer"] = list(target.prefer)
    if owner := os.environ.get("FLEET_OWNER"):
        spec["owner"] = owner
    return spec


def job_text(spec: dict[str, object]) -> str:
    """The job as the fleet CLI reads it. The gate runs on bare Python, without the server's
    dmw.kernel.json_forms (Q-133)."""
    return json.dumps(spec, indent=2)  # noqa: TID251


def run_on_fleet(
    cli: str, target_name: str, spec: dict[str, object], deadline_minutes: float
) -> int | None:
    """Submit the job, wait for it within the deadline, print its log; the gate's exit status,
    or None when the coordinator can't be reached."""
    job_id = submit(cli, spec)
    if job_id is None:
        return None
    print(
        f"Gate submitted as fleet job {job_id} ({spec['kind']}, {TARGETS[target_name].where}); "
        f"waiting up to {deadline_minutes:g} min. `fleet why {job_id}` says what it waits for.",
        flush=True,
    )
    try:
        ended = wait(cli, job_id, time.monotonic() + deadline_minutes * 60)
    except KeyboardInterrupt:
        capture([cli, "cancel", job_id])
        raise
    return report(job_id, ended)


def submit(cli: str, spec: dict[str, object]) -> str | None:
    """The job's id, or None when the coordinator can't be reached."""
    with tempfile.TemporaryDirectory(prefix="dmw-gate-job-") as folder:
        path = Path(folder) / "job.json"
        path.write_text(job_text(spec), encoding="utf-8")
        answer = capture([cli, "submit", str(path), "--json"])
    if answer.returncode == COORDINATOR_UNREACHABLE:
        return None
    if answer.returncode != 0:
        message = (
            f"the fleet refused the gate job: {answer.stderr.strip() or answer.stdout.strip()}"
        )
        raise GateError(message)
    submitted = json.loads(answer.stdout).get("submitted") or []
    if len(submitted) != 1:
        message = f"the fleet answered the gate job with {answer.stdout.strip()}"
        raise GateError(message)
    return str(submitted[0])


def wait(cli: str, job_id: str, deadline: float) -> dict[str, str]:
    """One `fleet wait` until the job ends: its answer (state, note, results path).

    Every few minutes, say why the job still waits. A coordinator restart ends a wait with
    exit 4: wait again. Past the deadline the job keeps its place, and the gate fails here."""
    last_reason = ""
    while time.monotonic() < deadline:
        with subprocess.Popen(  # noqa: S603 - argv built here, no shell
            [cli, "wait", job_id, "--json"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        ) as waiter:
            stdout = None
            while stdout is None and (remaining := deadline - time.monotonic()) > 0:
                try:
                    stdout, _ = waiter.communicate(timeout=min(remaining, WAIT_SLICE_SECONDS))
                except subprocess.TimeoutExpired:
                    if (reason := why(cli, job_id)) != last_reason:
                        print(f"  {reason}", flush=True)
                        last_reason = reason
            if stdout is None:
                waiter.kill()
                break
        if waiter.returncode == COORDINATOR_UNREACHABLE:
            print(f"  {job_id}: the coordinator is not answering; waiting again.", flush=True)
            time.sleep(RETRY_SECONDS)
            continue
        answer: dict[str, str] = json.loads(stdout)
        return answer
    message = (
        f"fleet job {job_id} did not end before the deadline. It keeps its place: "
        f"`fleet wait {job_id}`, then `fleet results {job_id}`; or `fleet cancel {job_id}`."
    )
    raise GateError(message)


def why(cli: str, job_id: str) -> str:
    answer = capture([cli, "why", job_id])
    return " ".join((answer.stdout or answer.stderr).split()) or "no answer"


def report(job_id: str, ended: dict[str, str]) -> int:
    """Print the job's gate log (whole when it failed) and end with the gate's summary line."""
    results = ended.get("results")
    log = Path(results) / LOG_NAME if results else None
    text = log.read_text(encoding="utf-8") if log is not None and log.is_file() else ""
    summary = next(
        (line for line in reversed(text.splitlines()) if line.startswith(SUMMARY_PREFIX)), None
    )
    if ended["state"] != "done" and text:
        print(text, end="")
    print(f"\nFleet job {job_id}: {ended['state']} ({ended.get('note') or 'no note'}).")
    if log is not None:
        print(f"Gate log: {log}")
    if summary is None:
        summary = f"GATE FAILED: fleet job {job_id} ended {ended['state']} without a gate summary."
    sys.stdout.flush()  # the summary stays the last line, also when stderr is not stdout
    print(f"\n{summary}", file=sys.stdout if ended["state"] == "done" else sys.stderr)
    return 0 if ended["state"] == "done" and summary.startswith("GATE PASSED") else 1


class Tee(io.TextIOBase):
    """A text stream that writes to its stream and to the job's log."""

    def __init__(self, stream: TextIO, log: TextIO) -> None:
        super().__init__()
        self.stream, self.log = stream, log

    @override
    def write(self, text: str) -> int:
        self.stream.write(text)
        self.log.write(text)
        return len(text)

    @override
    def flush(self) -> None:
        self.stream.flush()
        self.log.flush()


@contextlib.contextmanager
def logged_to_job_results() -> Iterator[None]:
    """Inside a fleet job: all the gate prints also goes to $FLEET_OUT/gate.log, which the fleet
    fetches after the step and the waiting side reads. (A Windows step has no shell to tee it.)"""
    results = os.environ.get("FLEET_OUT")
    if not results:
        message = "--fleet-job runs only inside a fleet job, which sets FLEET_OUT."
        raise GateError(message)
    streams = sys.stdout, sys.stderr
    with (Path(results) / LOG_NAME).open("w", encoding="utf-8") as log:
        sys.stdout, sys.stderr = Tee(streams[0], log), Tee(streams[1], log)
        try:
            yield
        finally:
            sys.stdout, sys.stderr = streams
