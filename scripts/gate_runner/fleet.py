# ruff: noqa: T201
"""The gate as a job on the fleet (OWL-RS's fleet-scheduler), through its CLI.

`just gate` submits one commit as one job, built here from a target below, never from a
hand-written job file: the committed HEAD, or, when HEAD lacks origin/v2, HEAD merged onto it
(`cli.gated_commit`, as a pull request's merge ref). The job runs this same gate on its host
(`--local --fleet-job`) and writes its output to the job's results; this side waits, reads them
back and ends with the gate's own summary line. Without a fleet CLI, or when its coordinator
can't be reached, the caller runs the gate here instead and says so; a job the fleet holds back
(a host's RAM guard, a busy queue) is waited for, never run around."""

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
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, Final, TextIO, override

from . import gta_input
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
MEMORY_SAMPLE_SECONDS: Final = 2
LINUX_STEP: Final = 'eval "$(sh scripts/fleet/install-toolchain.sh env)" && exec python "$@"'


@dataclass(frozen=True, slots=True)
class Target:
    """Where a fleet gate runs: the job kind, what it asks of its host, and what it runs there."""

    kind: str
    where: str
    cores: int
    ram_gb: int
    est_min: int
    # Minutes without progress after which the fleet calls the job stalled; None: its default.
    stall_after_min: int | None = None
    # Full gates choose between the builder kind above and the merge kind here.
    merge_kind: str | None = None
    packaged_has: tuple[str, ...] = ()
    # Added to the requirements the kind already sets (tables merge key by key).
    requires: Mapping[str, object] = field(default_factory=dict)
    gate_options: tuple[str, ...] = ()
    # Hosts the fleet should try first, best first.
    prefer: tuple[str, ...] = ()
    linux: bool = True
    # Ship the pinned GTA as a second git input, for hosts that can't read its repository.
    ships_gta: bool = False
    # Runs only the server tests the caller names (`--tests`), never the whole gate.
    focused: bool = False


# How each ask was set: ram_gb is the measured peak rise of the host's used memory during a gate
# (WSL and Docker included; every fleet run prints it, `Host memory during the gate`), plus the
# host's eviction floor and a sampling margin; est_min is the measured run time plus a margin.
# Until a target has a measurement, its ask stays the unmeasured first guess and says so.
# The database targets count MongoDB Search's mongot beside mongod (capped at the gate's 2 GiB
# like mongod): 1 GiB added on 27 Oct 2026, from its measured peak in the gate's stack, 0.6 GiB
# of container memory (0.33 GiB RSS) after 2,000 searches.
TARGETS: Final = {
    # Only this PC has the capability dmw.gate-local requires; it is the host `just gate` runs on.
    # est_min: 20.8-24.7 min without packaged install on 29 Oct 2026 (dmw-gate-this-pc-
    # fe42893d-88d8, 061b3315-089d, 814c5062-0642): 25 min. With it: 24.3-27.1 min
    # (5d2d23d2-bf29, 064d13c9-7b3a, a74277d4-1cf5); job() adds 6 min when selected.
    # ram_gb, provisional: 8.1 GB peak
    # rise in the full gate at 6209f1491 (dmw-gate-4b385287, 29 Oct 2026 05:03-05:25: 25.3 GB
    # available at the start, 17.2 GB at the lowest) and 8.0 GB at 067f607e5, as 8.4 and 8.0 GB on
    # 27 Oct (dmw-gate-this-pc-36698b18-acad, dmw-gate-this-pc-44f404b7-f0c2); plus this PC's 4 GB
    # eviction floor, plus about a fifth of the peak for spikes between samples: 14. The 17.4 GB
    # of dmw-gate-this-pc-060bfd15-d3d5-re1 is the outlier, to be measured again; at 25 the job
    # can't be admitted while about 26 GB are available.
    "this-pc": Target(
        kind="dmw.gate-local",
        merge_kind="dmw.gate-local-merge",
        where="this PC",
        cores=8,
        ram_gb=14,
        est_min=25,
        linux=sys.platform != "win32",
    ),
    # BV-7/F45, admitted on khaleesi-wsl on 30 Oct; only it has role dmw-full, so one ask serves
    # dmw.gate-full and dmw.gate-full-merge. ram_gb: 8.7 GB peak rise in the proof
    # (dmw-gate-khaleesi-proof-cf27844b-09f7, without the exchange stack) and 7.8 GB with the
    # one-time NRESE build (dmw-gate-linux-full-e4e189f4-b82d); plus khaleesi-wsl's eviction floor,
    # 0 (fleet config 120bfca), plus a fifth for spikes: 10.4, so 11 (the fleet owner, 30 Oct).
    # It is also the step's own limit there: its slice gets the ask plus max(10 %, 1 GB); the
    # containers run under Docker's cgroups. A host that gets dmw-full works it out again from
    # the largest floor among them. est_min: 16.0 min measured with the packaged stage and the
    # NRESE build: 15 + 6 for the packaged stage = 21 approved. The browser check needs
    # Chromium's system libraries: the host's chromium-deps.
    "linux-full": Target(
        kind="dmw.gate-full",
        merge_kind="dmw.gate-full-merge",
        where="a Linux test host with Docker",
        cores=8,
        ram_gb=11,
        est_min=15,
        stall_after_min=30,
        requires={"has": ["docker", "chromium-deps"], "os": "linux"},
        packaged_has=("docker", "docker-privileged", "chromium-deps"),
        ships_gta=True,
    ),
    # Any Linux test host: the checks that need no database. The WSL hosts first: office-pc and
    # phuoc-yu are OWL-RS's timing hosts (Johannes, 26 Oct 2026). The connector's tests install
    # GTA from the private HisQu/GTA repository, which these hosts can't read: the job brings the
    # pinned commit along (gta_input.py). Measured on gamergrill (dmw-gate-linux-7b8dc735-0d5d,
    # 27 Oct 2026, a warm host-cache snapshot): 2.1 GB peak rise, 4.4 min. gamergrill sets no
    # eviction floor. ram_gb: the peak about doubled, since a cold first run (`npm ci`) went
    # unsampled and a Linux step's slice cap is hard; est_min: 4.4 min plus a third. 29 Oct 2026:
    # ram_gb 4 to 5, the fleet owner's sizing of the same checks for its proofs on four hosts.
    "linux": Target(
        kind="dmw.gate",
        where="a Linux test host, database-free checks only",
        cores=4,
        ram_gb=5,
        est_min=6,
        requires={"os": "linux"},
        gate_options=("--static-only",),
        prefer=("khaleesi-wsl", "gamergrill"),
        ships_gta=True,
    ),
    # The server tests a builder names (`--tests`), on any host with swept Docker: the gate's
    # disposable MongoDB and mongot stack on the focused profile (scripts/mongo_search.py), no
    # exchange stack, no other check, no browser. Same installed-package slots as the gate, so a
    # job doesn't install the server's packages again. dmw.gate-docker owns the host requirements
    # and the sweep (the fleet owner, 31 Oct 2026); dmw.gate-full also asked for chromium-deps,
    # which only one host has, so focused jobs queued there one at a time. ram_gb: 1.2 GB host
    # peak in the proof dmw-gate-docker-pytest-8d147236-39c5 (30 Oct 2026, two workers, the
    # full-suite profile) and 1.6 GB on the focused profile in dmw-gate-docker-pytest-fbc8a0ce-
    # b745 (31 Oct 2026, 294 tests: mongod 0.96 GB of its 1 GiB, mongot 0.55 GB); the containers'
    # caps, 2 GiB together, are what they may grow to, which the ask must cover: 3. est_min:
    # unmeasured for larger selections; that proof ran 1.3 min.
    "docker-pytest": Target(
        kind="dmw.gate-docker",
        where="a Linux host with Docker, only the server tests named by --tests",
        cores=2,
        ram_gb=3,
        est_min=15,
        gate_options=("--only-mongo", "--stack-profile", "focused"),
        ships_gta=True,
        focused=True,
    ),
}


def fleet_cli() -> str | None:
    return os.environ.get(CLI_VARIABLE) or shutil.which("fleet")


def job(  # noqa: PLR0913 - the existing job inputs plus the explicit gate purpose and decision
    target_name: str,
    commit: str,
    checkout: Path,
    gate_options: list[str],
    workers: int | None,
    *,
    purpose: str | None = None,
    decides: str | None = None,
) -> dict[str, object]:
    """The fleet job that runs the gate on `commit` of `checkout`, on the target's host. Without
    a worker count, the gate uses as many workers as the job asks cores."""
    target = TARGETS[target_name]
    argv = ["scripts/gate.py", "--local", "--fleet-job", *target.gate_options, *gate_options]
    inputs: list[dict[str, object]] = [
        {"name": "checkout", "source": {"git": checkout.as_posix(), "rev": commit}}
    ]
    if target.ships_gta:
        # After the checkout: the fleet runs the job in its first git input.
        inputs.append(gta_input.fleet_input())
        argv.append("--gta-from-fleet-input")
    argv += ["--workers", str(workers or target.cores)]
    step = ["sh", "-c", LINUX_STEP, "gate", *argv] if target.linux else ["python", *argv]
    requirements: dict[str, object] = {
        **target.requires,
        "cores": target.cores,
        "ram_gb": target.ram_gb,
    }
    spec: dict[str, object] = {
        "id": f"dmw-gate-{target_name}-{commit[:8]}-{secrets.token_hex(2)}",
        "group": GROUP,
        "kind": target.merge_kind if purpose == "merge" else target.kind,
        "priority": PRIORITY,
        "priority_reason": decides if purpose == "merge" else PRIORITY_REASON,
        "est_min": target.est_min,
        "steps": [step],
        "requires": requirements,
        "inputs": inputs,
    }
    if target.stall_after_min is not None:
        spec["stall_after_min"] = target.stall_after_min
    if (
        "--packaged-install" in gate_options
        and gate_options[gate_options.index("--packaged-install") + 1] == "run"
        and not target.focused
        and "--tests" not in gate_options
        and "--static-only" not in target.gate_options
    ):
        # Serialized after the other checks. PK-0 proof on this PC (29 Oct): 216 s,
        # release build 3 GiB cgroup peak, then install-stack peaks totaling 1.39 GiB.
        # 5 GB covers the larger peak plus over a third; six minutes leaves two minutes
        # beyond the measured run for cold Docker layers and network variation. Linux also asks
        # for privileged Docker. This PC keeps dmw.gate-local's own `has`: a job-level `has`
        # would replace its host pin, letting a shared envelope host take it.
        if target.packaged_has:
            requirements["has"] = list(target.packaged_has)
        spec["requires"] = {**requirements, "ram_gb": max(target.ram_gb, 5)}
        spec["est_min"] = target.est_min + 6
    if target.prefer:
        spec["prefer"] = list(target.prefer)
    if owner := os.environ.get("FLEET_OWNER"):
        spec["owner"] = owner
    elif thread_id := os.environ.get("T3CODE_THREAD_ID"):
        spec["owner"] = f"t3:{thread_id}"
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
        raise GateError(message)
    return str(submitted[0])


def wait(cli: str, job_id: str, deadline: float) -> dict[str, str]:
    """One `fleet wait` until the job ends: its answer (state, note, results path).

    Every few minutes, say why the job still waits. A coordinator restart ends a wait with
    exit 4, or with an answer that isn't one (empty or not JSON, as after the restart of
    29 Oct 2026, 02:07): wait again. Past the deadline the job keeps its place, and the gate
    fails here, naming the last answer it couldn't read."""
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
    message = (
        f"fleet job {job_id} did not end before the deadline. It keeps its place: "
        f"`fleet wait {job_id}`, then `fleet results {job_id}`; or `fleet cancel {job_id}`."
    )
    if unread:
        message += f" The last `fleet wait` answer could not be read ({unread})."
    raise GateError(message)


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
    measurement a target's ram_gb comes from. Other work on the host counts too."""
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
        raise GateError(message)
    streams = sys.stdout, sys.stderr
    with (Path(results) / LOG_NAME).open("w", encoding="utf-8") as log:
        sys.stdout, sys.stderr = Tee(streams[0], log), Tee(streams[1], log)
        try:
            with host_memory_sampled():
                yield
        finally:
            sys.stdout, sys.stderr = streams
