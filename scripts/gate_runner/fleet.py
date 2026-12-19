# ruff: noqa: T201
"""The gate as a job on the fleet (OWL-RS's fleet-scheduler), through its CLI.

`just gate` submits each unit of one commit as one job, built here from its gate unit (plan.py),
never from a hand-written job file: the committed HEAD, or, when HEAD lacks origin/v2, HEAD merged
onto it (`cli.gated_commit`, as a pull request's merge ref). The job runs that unit on its host
(`--fleet-job`, the unit in its environment) and writes its output to the job's results; this
side waits, reads them back and ends with the gate's own summary line. A gate's jobs go to the
fleet as one set (fleet_set.py). Without a fleet CLI, or when its coordinator can't be reached,
the caller runs the same unit here instead and says so; a job the fleet holds back (a host's RAM
guard, a busy queue) is waited for, never run around."""

from __future__ import annotations

import contextlib
import datetime
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, replace
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final, TextIO, override

from . import avoided_hosts
from .common import CHECK_OUTPUTS_RESULT, COORDINATOR_UNREACHABLE, GateError, capture
from .memory import memory_sampled
from .plan import LANES, LONGEST_RUN, SHARD_ASKS, UNIT_VARIABLE, Need, Purpose, declared_containers

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from .plan import GateUnit

# The fleet CLI: `FLEET_CLI`, else `fleet` on PATH (fleet-scheduler/skills/fleet-jobs/SKILL.md).
CLI_VARIABLE: Final = "FLEET_CLI"
# The state of a job whose steps all ended well; `fleet wait --json` names any other end.
DONE: Final = "done"
CANCELLED: Final = "cancelled"
# DMW's jobs stay at or below 550, after OWL-RS's (the fleet's owner, 26 Oct 2026).
PRIORITY: Final = 540
# A gate waits for its longest lane, so the longest asks for 550 and each shorter one a point less
# per minute: the fleet starts equal priorities shortest first (its TR-220, gate report 7 Dec 2026).
PRIORITY_CEILING: Final = 550
PRIORITY_REASON: Final = "DMW's gate before a push (`just gate`); DMW stays at or below 550"
GROUP: Final = "dmw"
# Inside a job: the host's DMW cache (scripts/fleet/README.md), the root the Linux toolchain uses
# too (install-toolchain.sh), so installed packages and Pythons outlive the job's own directory,
# which the fleet removes when the job ends: its snapshot slots, and on Windows uv's own folders.
HOST_CACHE: Final = Path("~/fleet/cache/dmw-gate")
HOST_SNAPSHOTS: Final = HOST_CACHE / "gate-snapshots"
# The job's output, under $FLEET_OUT; the waiting side prints its summary line.
LOG_NAME: Final = "gate.log"
SUMMARY_PREFIX: Final = "GATE "
# How often the waiting side says why the job still waits.
WAIT_SLICE_SECONDS: Final = 300
RETRY_SECONDS: Final = 15
# A set's address on the fleet CLI (`fleet wait|cancel|status|results set:ID`).
SET_PREFIX: Final = "set:"
# The ref each gate job's checkout input tracks beside the commit it pins: the gate moves it to
# the commit its jobs check out (fleet_set.shipped_commit), so the fleet marks this worktree's
# older gates stale (`fleet list --mine`) while each job still runs exactly its own commit. Per
# worktree, never pushed.
GATE_REF: Final = "refs/worktree/dmw-gate"
# Where a proof's commit lives while its job runs, one ref each (proof.py); never the gate ref, so
# no gate supersedes a proof.
PROOF_REFS: Final = "refs/proofs/"
# Beyond a lane's two bounds, how long the waiter keeps waiting for the fleet to say it ended.
WAIT_MARGIN_MINUTES: Final = 15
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
# Ranks with merge gates for a job that decides a deploy: a sandbox, a rehearsal (fleet's class).
DEPLOY_CHECK_CLASS: Final = "deploy-check"
# The fleet's job spec that reads a job's declared containers (fleet F61), and the kind of a
# Docker job whose containers are all declared: the one a host the fleet keeps under an envelope
# takes. The fleet refuses an undeclared Docker job such a host could take (since its 08655db,
# whichever kind), so every lane that can declares (plan.declared_containers).
DECLARED_CONTAINERS_SPEC: Final = 9
DECLARED_KIND: Final = "dmw.gate-db"


class FleetError(GateError):
    """The fleet refused a job, answered what can't be read, or a job didn't end in time: the
    name a tool other than the gate catches (`just sandbox`); a GateError, so the gate's own
    handling stays as it is."""


def fleet_cli() -> str | None:
    return os.environ.get(CLI_VARIABLE) or shutil.which("fleet")


def owner() -> str | None:
    """Who owns a DMW fleet job, a gate's, a sandbox's or a rehearsal's: FLEET_OWNER, else the
    T3 thread that submits it; None leaves the fleet's own behaviour."""
    if named := os.environ.get("FLEET_OWNER"):
        return named
    if thread_id := os.environ.get("T3CODE_THREAD_ID"):
        return f"t3:{thread_id}"
    return None


def owned_argv(cli: str, *arguments: str) -> list[str]:
    """A fleet CLI call that says whose it is: a cancel's `by`, a wait's claim and `list --mine`
    name the owner, not this PC's user (the orchestrator, 7 Nov 2026)."""
    named = owner()
    return [cli, *arguments, *(["--owner", named] if named else [])]


def call(
    cli: str, *arguments: str, timeout: float | None = None
) -> subprocess.CompletedProcess[str]:
    """One fleet CLI call, naming its owner, and its outcome whatever its exit code; past
    `timeout` seconds the CLI is stopped (subprocess.TimeoutExpired)."""
    return capture(owned_argv(cli, *arguments), timeout=timeout)


@dataclass(frozen=True, slots=True)
class Deadlines:
    """A lane's two bounds, both the fleet's to keep: how long it may wait to start
    (`start_deadline_min`, the queue) and how long it may run once started (`step_deadline_min`).
    The waiter's own bound is their sum and a margin; past it the waiter stops waiting and cancels
    nothing (the orchestrator, 7 Nov 2026: a waiter's deadline cancelled queued lanes)."""

    run_minutes: int
    start_minutes: int

    @property
    def waiter_minutes(self) -> int:
        return self.start_minutes + self.run_minutes + WAIT_MARGIN_MINUTES


def holding(ram_gb: int, containers: Sequence[Mapping[str, str | float]]) -> int:
    """A job's ram_gb with its declared containers' memory in it. The fleet takes declared
    containers off the step's limit (ask plus a tenth, at least 1 GB), so the ask holds them too
    and the step keeps the limit its own peak was sized for. The gate and the sandbox ask so."""
    return ram_gb + math.ceil(sum(float(each["memory_gb"]) for each in containers))


def job_stem(unit: GateUnit) -> str:
    """A unit's job id before its set's suffix: its lane and commit."""
    return f"dmw-gate-{unit.label}-{unit.revision[:8]}"


def job(  # noqa: PLR0913 - a unit, its checkout, input, ref, bounds and declaration
    unit: GateUnit,
    checkout: Path,
    *,
    shipped: str | None = None,
    tracks: str = GATE_REF,
    deadlines: Deadlines | None = None,
    declare: bool = True,
) -> dict[str, object]:
    """The fleet job that runs `unit` on its lane's host: its one git input (the fleet's F150)
    pinned to the commit its set `shipped` (fleet_set.shipped_commit), else to the unit's own,
    with the ref it `tracks` for the fleet's stale mark; the unit in its environment (plan.py);
    what the lane asks; and its `deadlines`. Its id names its lane and commit; the set it joins
    adds its own suffix (fleet_set.py). Without a worker count, the gate uses as many workers as
    the job asks cores. Without `declare`, it declares no containers (confirm.py)."""
    lane = LANES[unit.lane]
    needs, ask = lane.needs, SHARD_ASKS.get(unit.shard, lane.ask)
    kind = KINDS[needs]
    if unit.purpose is Purpose.MERGE:
        kind = MERGE_TWINS.get(kind, kind)
    held = declared_containers(unit)  # undeclared too, its containers run beside the step
    ram_gb = holding(ask.ram_gb, held) if held else ask.ram_gb
    if containers := (held if declare else None):
        kind = DECLARED_KIND
    unit = replace(unit, workers=unit.workers or ask.cores)
    source = {"git": checkout.as_posix(), "rev": shipped or unit.revision, "tracks": tracks}
    argv = ["scripts/gate.py", "--fleet-job"]
    step = ["sh", "-c", LINUX_STEP, "gate", *argv] if lane.linux else ["python", *argv]
    capabilities = sorted(CAPABILITIES[need] for need in needs if need in CAPABILITIES)
    requirements: dict[str, object] = {
        **({"os": "linux"} if lane.linux else {}),
        **({"has": capabilities} if capabilities else {}),
        "cores": ask.cores,
        "ram_gb": ram_gb,
    }
    spec: dict[str, object] = {
        "id": job_stem(unit),
        "group": GROUP,
        "kind": kind,
        "priority": max(PRIORITY, PRIORITY_CEILING - (LONGEST_RUN - ask.est_min)),
        "priority_reason": unit.decides if unit.purpose is Purpose.MERGE else PRIORITY_REASON,
        "est_min": ask.est_min,
        "steps": [step],
        "requires": requirements,
        "inputs": [{"name": "checkout", "source": source}],
        "env": {UNIT_VARIABLE: unit.to_json()},
    }
    if unit.purpose is Purpose.MERGE:
        spec["priority_class"] = MERGE_GATE_CLASS
    if containers:
        spec["spec"] = DECLARED_CONTAINERS_SPEC
        spec["containers"] = containers
    if lane.stall_after_min is not None:
        spec["stall_after_min"] = lane.stall_after_min
    if deadlines is not None:
        spec["step_deadline_min"] = deadlines.run_minutes
        spec["start_deadline_min"] = deadlines.start_minutes
    if (named := owner()) is not None:
        spec["owner"] = named
    return spec


def job_text(spec: dict[str, object]) -> str:
    """The job as the fleet CLI reads it, and as a dry run prints it. It declares that its end
    tells no webhook (`notify = false`, fleet's F99 result contract): whoever submits a DMW job
    waits on it (`fleet wait`) or reads its results (`fleet results`), while an undeclared job
    still tells its owner's webhook. The gate runs on bare Python, without the server's
    dmw.kernel.json_forms (Q-133)."""
    return json.dumps({**spec, "notify": False}, indent=2)  # noqa: TID251


def submit(cli: str, spec: dict[str, object]) -> str | None:
    """The job's id, kept off the hosts DMW avoids (avoided_hosts.py), or None when the
    coordinator can't be reached."""
    if (kept := avoided_hosts.avoiding(partial(call, cli), [spec], job_text(spec))) is None:
        return None
    (spec,) = kept
    with tempfile.TemporaryDirectory(prefix="dmw-gate-job-") as folder:
        path = Path(folder) / "job.json"
        path.write_text(job_text(spec), encoding="utf-8")
        answer = call(cli, "submit", str(path), "--json")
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
    """One `fleet wait` until the job, or the set (`set:ID`), ends: its answer (state, note, and
    a job's results path).

    Every few minutes, say why it still waits. A coordinator restart ends a wait with
    exit 4, or with an answer that isn't one (empty or not JSON, as after the restart of
    29 Oct 2026, 02:07): wait again. Past the deadline the wait fails, naming the last answer
    it couldn't read; whoever waits decides what follows (the gate cancels nothing, JobSet
    cancels its jobs)."""
    last_reason, unread = "", ""
    while time.monotonic() < deadline:
        with subprocess.Popen(  # noqa: S603 - argv built here, no shell
            owned_argv(cli, "wait", job_id, "--json"),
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
                    # Every slice, so a waiter that stopped shows when (17 Nov: exit 1, no verdict).
                    stamp = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
                    print(f"  waiter {os.getpid()} still waits on {job_id} at {stamp}", flush=True)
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
    """Fleet jobs submitted and waited for together: `just sandbox`'s jobs (the gate's lanes are
    one of the fleet's own sets, fleet_set.py). It waits on each job as `wait` does, side by side.
    Once the set can't pass, it cancels the jobs still open: on a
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
            answer = call(self.cli, "results", job_id, "--to", str(to))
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
            answer = call(self.cli, "cancel", job_id)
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
    """Why a job still waits (`fleet why`), or where a set stands (`fleet status set:ID`)."""
    verb = "status" if job_id.startswith(SET_PREFIX) else "why"
    answer = call(cli, verb, job_id)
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
            with memory_sampled():
                yield
        finally:
            sys.stdout, sys.stderr = streams
