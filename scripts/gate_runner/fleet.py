# ruff: noqa: T201
"""The gate as a job on the fleet (OWL-RS's fleet-scheduler), through its CLI.

`just gate` submits one commit as one job, built here from its gate unit (plan.py), never from a
hand-written job file: the committed HEAD, or, when HEAD lacks origin/v2, HEAD merged onto it
(`cli.gated_commit`, as a pull request's merge ref). The job runs that unit on its host
(`--fleet-job`, the unit in its environment) and writes its output to the job's results; this
side waits, reads them back and ends with the gate's own summary line. Without a fleet CLI, or
when its coordinator can't be reached, the caller runs the same unit here instead and says so; a
job the fleet holds back (a host's RAM guard, a busy queue) is waited for, never run around."""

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
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, Final, TextIO, override

from . import gta_input
from .common import CHECK_OUTPUTS_RESULT, GateError, capture
from .plan import LANES, UNIT_VARIABLE, Need, Purpose

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from .plan import GateUnit

# The fleet CLI: `FLEET_CLI`, else `fleet` on PATH (fleet-scheduler/skills/fleet-jobs/SKILL.md).
CLI_VARIABLE: Final = "FLEET_CLI"
# The CLI's exit status when it can't reach the coordinator; during `wait` it means "wait again".
COORDINATOR_UNREACHABLE: Final = 4
# The state of a job whose steps all ended well; `fleet wait --json` names any other end.
DONE: Final = "done"
CANCELLED: Final = "cancelled"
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
MEMORY_SAMPLE_SECONDS: Final = 2
LINUX_STEP: Final = 'eval "$(sh scripts/fleet/install-toolchain.sh env)" && exec python "$@"'


# One kind for each set of needs (the fleet owner, 31 Oct 2026); the kind owns its hosts, roles
# and sweeps, so a job adds only the capabilities it needs beyond them.
KINDS: Final[Mapping[frozenset[Need], str]] = {
    frozenset(): "dmw.gate",
    frozenset({Need.DOCKER}): "dmw.gate-docker",
    frozenset({Need.DOCKER, Need.CHROMIUM}): "dmw.gate-full",
    frozenset({Need.DOCKER, Need.DOCKER_PRIVILEGED}): "dmw.gate-full",
    frozenset({Need.WINDOWS_RUST}): "dmw.gate-windows",
}
# Merge gates of this kind take its twin until the fleet folds it in (its F64).
MERGE_TWINS: Final = {"dmw.gate-full": "dmw.gate-full-merge"}
# A job-level `has` replaces its kind's, so it names every capability the lane needs.
CAPABILITIES: Final = {
    Need.DOCKER: "docker",
    Need.CHROMIUM: "chromium-deps",
    Need.DOCKER_PRIVILEGED: "docker-privileged",
    Need.WINDOWS_RUST: "rust",
}
# Lifts a kind's ceiling for a gate that decides a merge (fleet F64); the grant sets its height.
MERGE_GATE_CLASS: Final = "merge-gate"


class FleetError(GateError):
    """The fleet refused a job, answered what can't be read, or a job didn't end in time: the
    name a tool other than the gate catches (`just sandbox`); a GateError, so the gate's own
    handling stays as it is."""


def fleet_cli() -> str | None:
    return os.environ.get(CLI_VARIABLE) or shutil.which("fleet")


def job(unit: GateUnit, checkout: Path) -> dict[str, object]:
    """The fleet job that runs `unit` on its lane's host: the commit as its first git input, the
    unit in its environment (plan.py), and what the lane asks. Without a worker count, the gate
    uses as many workers as the job asks cores."""
    lane = LANES[unit.lane]
    needs, ask = lane.needs, lane.ask
    kind = KINDS[needs]
    if unit.purpose is Purpose.MERGE:
        kind = MERGE_TWINS.get(kind, kind)
    unit = replace(unit, workers=unit.workers or ask.cores)
    inputs: list[dict[str, object]] = [
        {"name": "checkout", "source": {"git": checkout.as_posix(), "rev": unit.revision}}
    ]
    if lane.ships_gta:
        # After the checkout: the fleet runs the job in its first git input.
        inputs.append(gta_input.fleet_input(unit.revision))
    argv = ["scripts/gate.py", "--fleet-job"]
    step = ["sh", "-c", LINUX_STEP, "gate", *argv] if lane.linux else ["python", *argv]
    capabilities = sorted(CAPABILITIES[need] for need in needs if need in CAPABILITIES)
    requirements: dict[str, object] = {
        **({"os": "linux"} if lane.linux else {}),
        **({"has": capabilities} if capabilities else {}),
        "cores": ask.cores,
        "ram_gb": ask.ram_gb,
    }
    spec: dict[str, object] = {
        "id": f"dmw-gate-{unit.label}-{unit.revision[:8]}-{secrets.token_hex(2)}",
        "group": GROUP,
        "kind": kind,
        "priority": PRIORITY,
        "priority_reason": unit.decides if unit.purpose is Purpose.MERGE else PRIORITY_REASON,
        "est_min": ask.est_min,
        "steps": [step],
        "requires": requirements,
        "inputs": inputs,
        "env": {UNIT_VARIABLE: unit.to_json()},
    }
    if unit.purpose is Purpose.MERGE:
        spec["priority_class"] = MERGE_GATE_CLASS
    if lane.stall_after_min is not None:
        spec["stall_after_min"] = lane.stall_after_min
    if owner := os.environ.get("FLEET_OWNER"):
        spec["owner"] = owner
    elif thread_id := os.environ.get("T3CODE_THREAD_ID"):
        spec["owner"] = f"t3:{thread_id}"
    return spec


def job_text(spec: dict[str, object]) -> str:
    """The job as the fleet CLI reads it. The gate runs on bare Python, without the server's
    dmw.kernel.json_forms (Q-133)."""
    return json.dumps(spec, indent=2)  # noqa: TID251


def run_set(
    cli: str, units: Sequence[GateUnit], checkout: Path, deadline_minutes: float
) -> int | None:
    """One job for each unit, waited for together within the deadline; each job's log line and
    then one verdict naming the lanes that failed, and those cancelled once one had (JobSet).
    A merge gate cancels the rest on its first failed lane, freeing the fleet; a builder's lets
    every lane end, so one round reports each lane's verdict (PK-4+5, 31 Oct 2026: a focused
    failure cancelled the static and server lanes). The gate's exit status, or None when the
    coordinator can't be reached before any job was queued."""
    merge = any(unit.purpose is Purpose.MERGE for unit in units)
    jobs = JobSet(cli, cancel_on_failure=merge)
    if jobs.submit([job(unit, checkout) for unit in units]) is None:
        return None
    lanes = dict(zip(jobs.ids, (unit.label for unit in units), strict=True))
    for job_id, lane in lanes.items():
        print(f"Gate lane {lane}: fleet job {job_id}; `fleet why {job_id}` says what it waits for.")
    print(f"Waiting up to {deadline_minutes:g} min for {len(lanes)} jobs.", flush=True)
    ended = jobs.wait_all(time.monotonic() + deadline_minutes * 60)
    not_passed = [job_id for job_id in jobs.ids if report(job_id, ended[job_id]) != 0]
    cancelled = [lanes[job] for job in not_passed if ended[job].get("state") == CANCELLED]
    failed = [lanes[job] for job in not_passed if lanes[job] not in cancelled]
    revision = units[0].revision[:9]
    sys.stdout.flush()  # the verdict stays the last line, also when stderr is not stdout
    if not_passed:
        named = [f"lanes {', '.join(failed)} failed"] if failed else []
        named += [f"lanes {', '.join(cancelled)} cancelled"] if cancelled else []
        print(f"\nGATE FAILED at {revision}: {'; '.join(named)}.", file=sys.stderr)
        return 1
    print(f"\nGATE PASSED at {revision}: lanes {', '.join(lanes.values())} passed.")
    return 0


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
        raise FleetError(message)
    try:
        submitted = json.loads(answer.stdout).get("submitted") or []
    except (json.JSONDecodeError, AttributeError):
        # Not resubmitted: the job may be queued already (`fleet list --mine` says).
        submitted = []
    if len(submitted) != 1:
        message = (
            f"the fleet answered the gate job with {answer.stdout.strip()!r}; "
            "`fleet list --mine` says whether it was queued"
        )
        raise FleetError(message)
    return str(submitted[0])


def wait(cli: str, job_id: str, deadline: float) -> dict[str, str]:
    """One `fleet wait` until the job ends: its answer (state, note, results path).

    Every few minutes, say why the job still waits. A coordinator restart ends a wait with
    exit 4, or with an answer that isn't one (empty or not JSON, as after the restart of
    29 Oct 2026, 02:07): wait again. Past the deadline the wait fails, naming the last answer
    it couldn't read; whoever waits decides the job's fate (JobSet cancels it)."""
    last_reason, unread = "", ""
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
        if (answer := ended_answer(stdout)) is not None:
            return answer
        unread = f"exit {waiter.returncode}, output {stdout.strip()[:200]!r}"
        if waiter.returncode == COORDINATOR_UNREACHABLE:
            print(f"  {job_id}: the coordinator is not answering; waiting again.", flush=True)
        else:
            print(f"  {job_id}: `fleet wait` gave no answer ({unread}); waiting again.", flush=True)
        time.sleep(max(0.0, min(RETRY_SECONDS, deadline - time.monotonic())))
    message = f"fleet job {job_id} did not end before the deadline."
    if unread:
        message += f" The last `fleet wait` answer could not be read ({unread})."
    raise FleetError(message)


@dataclass(slots=True)
class JobSet:
    """Fleet jobs submitted and waited for together: the gate's lanes, or `just sandbox`'s jobs.
    The fleet has no wait or cancel for a set yet (its F63), so the set waits on each job as
    `wait` does, side by side. Once the set can't pass, it cancels the jobs still open: on a
    refusal, a wait that fails, or an interrupt (the signed-off shape, 31 Oct 2026; Sol r1 on
    slice 2); and, with `cancel_on_failure`, on a job that ends other than done. Without it the
    rest run on, so one round reports every job's end (a builder's gate)."""

    cli: str
    cancel_on_failure: bool = True
    ids: list[str] = field(default_factory=list)
    ended: dict[str, dict[str, str]] = field(default_factory=dict)
    cancelled: list[str] = field(default_factory=list)

    def submit(self, specs: Sequence[dict[str, object]]) -> list[str] | None:
        """Each spec as a job, in order; None when the coordinator can't be reached before any
        was queued. A refusal, the coordinator gone after some were queued, or an interrupt
        cancels those queued."""
        try:
            for spec in specs:
                if (job_id := submit(self.cli, spec)) is None:
                    if not self.ids:
                        return None
                    message = f"the coordinator went away after {len(self.ids)} jobs were queued"
                    raise FleetError(message)  # noqa: TRY301 - cancelled with the others below
                self.ids.append(job_id)
        except BaseException:
            self.cancel_open()
            raise
        return list(self.ids)

    def wait_all(self, deadline: float) -> dict[str, dict[str, str]]:
        """Each job's end (state, note, results path), taken as it comes, until `deadline`. With
        `cancel_on_failure`, the first that ends other than done cancels the rest, whose waits
        then end as cancelled; a wait that fails, or an interrupt, cancels those still open and
        ends the set."""
        waiting = [job_id for job_id in self.ids if job_id not in self.ended]
        with ThreadPoolExecutor(max_workers=max(1, len(waiting))) as pool:
            futures = {pool.submit(wait, self.cli, job_id, deadline): job_id for job_id in waiting}

            def record_ended() -> None:
                """Every wait that has already answered, before anything is chosen to cancel:
                a job that ended while another's end was read is not open (Sol r2)."""
                for future, job_id in futures.items():
                    if future.done() and future.exception() is None:
                        self.ended.setdefault(job_id, future.result())

            try:
                for future in as_completed(futures):
                    self.ended[futures[future]] = answer = future.result()
                    if answer.get("state") != DONE and self.cancel_on_failure:
                        record_ended()
                        self.cancel_open()
            except FleetError as error:
                record_ended()
                self.cancel_open()
                message = (
                    f"{error} The set's jobs cancelled: {', '.join(self.cancelled) or 'none'}."
                )
                if left := self.still_open():
                    message += (
                        f" Not confirmed cancelled, so they may still run: {', '.join(left)}."
                    )
                raise FleetError(message) from error
            except BaseException:
                # An interrupt or any other error: nothing of the set runs on unwatched. Once
                # every wait has answered, as when the loop ends, nothing is open.
                self.cancel_open()
                raise
        return dict(self.ended)

    def results(self, to: Path) -> dict[str, Path]:
        """Each ended job's results copied to `to/<id>` (`fleet results <id> --to`)."""
        copied: dict[str, Path] = {}
        for job_id in self.ended:
            answer = capture([self.cli, "results", job_id, "--to", str(to)])
            if answer.returncode != 0:
                message = f"`fleet results {job_id}` failed: {answer.stderr.strip()}"
                raise FleetError(message)
            copied[job_id] = to / job_id
        return copied

    def cancel_open(self) -> list[str]:
        """Cancel every job still open; the ones the fleet confirms cancelled now. A cancel it
        doesn't confirm (the coordinator gone, say) leaves its job open: said aloud with the
        command to repeat, and tried again by the next call (Sol r3 on slice 2)."""
        now: list[str] = []
        for job_id in self.still_open():
            answer = capture([self.cli, "cancel", job_id])
            if answer.returncode != 0:
                detail = answer.stderr.strip() or f"exit {answer.returncode}"
                print(
                    f"  `fleet cancel {job_id}` failed ({detail}): it may still run.",
                    file=sys.stderr,
                    flush=True,
                )
                continue
            self.cancelled.append(job_id)
            now.append(job_id)
        return now

    def still_open(self) -> list[str]:
        """The set's jobs neither ended nor confirmed cancelled."""
        return [job for job in self.ids if job not in self.ended and job not in self.cancelled]


def ended_answer(stdout: str) -> dict[str, str] | None:
    """`fleet wait --json`'s answer for an ended job, or None when there is none to read."""
    try:
        answer = json.loads(stdout)
    except json.JSONDecodeError:
        return None
    return answer if isinstance(answer, dict) and isinstance(answer.get("state"), str) else None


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
        # What a check left to apply, such as check-generated's patch of the fresh files.
        if (outputs := log.parent / CHECK_OUTPUTS_RESULT).is_dir():
            print(f"Check outputs: {outputs}")
    if summary is None:
        summary = f"GATE FAILED: fleet job {job_id} ended {ended['state']} without a gate summary."
    sys.stdout.flush()  # the summary stays the last line, also when stderr is not stdout
    print(f"\n{summary}", file=sys.stdout if ended["state"] == "done" else sys.stderr)
    return 0 if ended["state"] == "done" and summary.startswith("GATE PASSED") else 1


def available_memory_gb() -> float:
    """The host's available memory: what the fleet's own probe reads (MemAvailable; on Windows,
    free and standby pages), so Docker's and WSL's VMs count as used."""
    if sys.platform == "win32":
        import ctypes  # noqa: PLC0415 - platform-specific

        class MemoryStatus(ctypes.Structure):
            _fields_: ClassVar = [
                ("length", ctypes.c_ulong),
                ("load", ctypes.c_ulong),
                ("total_physical", ctypes.c_ulonglong),
                ("available_physical", ctypes.c_ulonglong),
                ("rest", ctypes.c_ulonglong * 5),
            ]

        status = MemoryStatus(length=ctypes.sizeof(MemoryStatus))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        available_bytes = float(status.available_physical)
    else:
        with Path("/proc/meminfo").open(encoding="ascii") as meminfo:
            line = next(line for line in meminfo if line.startswith("MemAvailable:"))
        available_bytes = float(line.split()[1]) * 1024
    return available_bytes / 2**30


@contextlib.contextmanager
def host_memory_sampled() -> Iterator[None]:
    """Sample the host's available memory while the gate runs, then print its peak rise: the
    measurement a lane's ram_gb comes from (plan.py). Other work on the host counts too."""
    samples = [available_memory_gb()]
    stop = threading.Event()

    def sample() -> None:
        while not stop.wait(MEMORY_SAMPLE_SECONDS):
            samples.append(available_memory_gb())

    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    try:
        yield
    finally:
        stop.set()
        sampler.join()
        print(
            f"\nHost memory during the gate: {samples[0] - min(samples):.1f} GB peak rise "
            f"(available {samples[0]:.1f} GB at the start, {min(samples):.1f} GB at the lowest; "
            f"{len(samples)} samples, every {MEMORY_SAMPLE_SECONDS} s).",
            flush=True,
        )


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
        raise FleetError(message)
    streams = sys.stdout, sys.stderr
    with (Path(results) / LOG_NAME).open("w", encoding="utf-8") as log:
        sys.stdout, sys.stderr = Tee(streams[0], log), Tee(streams[1], log)
        try:
            with host_memory_sampled():
                yield
        finally:
            sys.stdout, sys.stderr = streams
