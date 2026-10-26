# ruff: noqa: T201, S603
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
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, TextIO, override

from .common import GateError

if TYPE_CHECKING:
    from collections.abc import Iterator

# The fleet CLI: `FLEET_CLI`, else `fleet` on PATH (fleet-scheduler/skills/fleet-jobs/SKILL.md).
CLI_VARIABLE: Final = "FLEET_CLI"
# The CLI's exit status when it can't reach the coordinator; during `wait` it means "wait again".
COORDINATOR_UNREACHABLE: Final = 4
# DMW's jobs stay at or below 550, after OWL-RS's (the fleet's owner, 26 Oct 2026).
PRIORITY: Final = 540
PRIORITY_REASON: Final = "DMW's gate before a push (`just gate`); DMW stays at or below 550"
GROUP: Final = "dmw"
# The job's output, under $FLEET_OUT; the waiting side prints its summary line.
LOG_NAME: Final = "gate.log"
SUMMARY_PREFIX: Final = "GATE "
# How long one `fleet wait` runs before this side reports why the job still waits.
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
    requires: tuple[tuple[str, object], ...] = ()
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
        requires=(("has", ["docker"]), ("os", "linux")),
        gate_options=("--exchange-if-built",),
    ),
    # Any Linux test host: the checks that need no database. The WSL hosts first: office-pc and
    # phuoc-yu are OWL-RS's timing hosts (Johannes, 26 Oct 2026).
    "linux": Target(
        kind="dmw.gate",
        where="a Linux test host, database-free checks only",
        cores=4,
        ram_gb=6,
        est_min=15,
        requires=(("os", "linux"),),
        gate_options=("--static-only",),
        prefer=("khaleesi-wsl", "gamergrill"),
    ),
}


def fleet_cli() -> str | None:
    return os.environ.get(CLI_VARIABLE) or shutil.which("fleet")


def coordinator_reachable(cli: str) -> bool:
    listing = subprocess.run(
        [cli, "list", "--json"],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        check=False,
    )
    if listing.returncode == COORDINATOR_UNREACHABLE:
        return False
    if listing.returncode != 0:
        message = f"`fleet list` failed (exit {listing.returncode}): {listing.stderr.strip()}"
        raise GateError(message)
    return True


def job(
    target_name: str, commit: str, checkout: Path, gate_options: list[str]
) -> dict[str, object]:
    """The fleet job that runs the gate on `commit` of `checkout`, on the target's host."""
    target = TARGETS[target_name]
    argv = ["scripts/gate.py", "--local", "--fleet-job", *target.gate_options, *gate_options]
    if "--workers" not in gate_options:
        argv += ["--workers", str(target.cores)]
    step = ["sh", "-c", LINUX_STEP, "gate", *argv] if target.linux else ["python", *argv]
    spec: dict[str, object] = {
        "id": f"dmw-gate-{target_name}-{commit[:8]}-{secrets.token_hex(2)}",
        "group": GROUP,
        "kind": target.kind,
        "priority": PRIORITY,
        "priority_reason": PRIORITY_REASON,
        "est_min": target.est_min,
        "steps": [step],
        "requires": {**dict(target.requires), "cores": target.cores, "ram_gb": target.ram_gb},
        "inputs": [{"name": "checkout", "source": {"git": checkout.as_posix(), "rev": commit}}],
    }
    if target.prefer:
        spec["prefer"] = list(target.prefer)
    if owner := os.environ.get("FLEET_OWNER"):
        spec["owner"] = owner
    return spec


def run_on_fleet(
    cli: str, target_name: str, spec: dict[str, object], deadline_minutes: float
) -> int:
    """Submit the job, wait for it within the deadline, print its log; the gate's exit status."""
    job_id = submit(cli, spec)
    print(
        f"Gate submitted as fleet job {job_id} ({spec['kind']}, {TARGETS[target_name].where}); "
        f"waiting up to {deadline_minutes:g} min. `fleet why {job_id}` says what it waits for.",
        flush=True,
    )
    try:
        ended = wait(cli, job_id, time.monotonic() + deadline_minutes * 60)
    except KeyboardInterrupt:
        subprocess.run([cli, "cancel", job_id], stdin=subprocess.DEVNULL, check=False)
        raise
    return report(job_id, ended)


def job_text(spec: dict[str, object]) -> str:
    """The job as the fleet CLI reads it. The gate runs on bare Python, without the server's
    dmw.kernel.json_forms (Q-133)."""
    return json.dumps(spec, indent=2)  # noqa: TID251


def submit(cli: str, spec: dict[str, object]) -> str:
    with tempfile.TemporaryDirectory(prefix="dmw-gate-job-") as folder:
        path = Path(folder) / "job.json"
        path.write_text(job_text(spec), encoding="utf-8")
        answer = subprocess.run(
            [cli, "submit", str(path), "--json"],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            check=False,
        )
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
    """`fleet wait` in slices until the job ends: its answer (state, note, results path).

    A coordinator restart ends a wait with exit 4: wait again. Between slices, say why the job
    still waits. Past the deadline the job keeps its place, and the gate fails here."""
    last_reason = ""
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            waited = subprocess.run(
                [cli, "wait", job_id, "--json"],
                stdout=subprocess.PIPE,
                text=True,
                stdin=subprocess.DEVNULL,
                timeout=min(remaining, WAIT_SLICE_SECONDS),
                check=False,
            )
        except subprocess.TimeoutExpired:
            reason = why(cli, job_id)
            if reason != last_reason:
                print(f"  {job_id}: {reason}", flush=True)
                last_reason = reason
            continue
        if waited.returncode == COORDINATOR_UNREACHABLE:
            print(f"  {job_id}: the coordinator is not answering; waiting again.", flush=True)
            time.sleep(RETRY_SECONDS)
            continue
        answer: dict[str, str] = json.loads(waited.stdout)
        return answer
    message = (
        f"fleet job {job_id} did not end before the deadline. It keeps its place: "
        f"`fleet wait {job_id}`, then `fleet results {job_id}`; or `fleet cancel {job_id}`."
    )
    raise GateError(message)


def why(cli: str, job_id: str) -> str:
    answer = subprocess.run(
        [cli, "why", job_id], capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False
    )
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
    fetches after the step and the waiting side reads."""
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
