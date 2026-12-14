# ruff: noqa: T201
"""A held stack's session on the asking PC: `just sandbox up` and `down`.

`up` submits a held job (held.py) on a free port of this PC, waits until its up step has
ended, fetches the seed's accounts, forwards that port to the job's host (`fleet forward`, which
ends with the job), pairs and runs the walkers' connectors (connectors.py), and keeps them
running until `down`, the job's end or the forward's. Run it as a background task: it stays in
the foreground until then. Whatever ended it, the connectors forget the stack, the forward
stops, the hold step is asked to end itself through a second forward (its control port), so the
fleet fetches its outputs, and the job is cancelled only when it can't be asked or doesn't end
in time (a cancelled step's outputs are released unfetched). The job's logs then come back into
the run folder, its server.log through the hold's end among them.

The run folder, `.local/sandbox.runs/<run>/` beside the shared checkout, has the layout the walk
helpers read: state.json (origin, worktree, connector_exe, phase, job), accounts.json,
connectors/<role>/, logs/ (connector-<role>.log, forward.log, control-forward.log), and job/<id>/
(the job's results at the end: up.json, hold.json, logs/server.log and web.log)."""

from __future__ import annotations

import json
import os
import secrets
import shutil
import socket
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from gate_runner import fleet
from gate_runner.common import ROOT, GateError, capture, run, tool
from gate_runner.snapshot import try_lock
from worktree_guards import SHARED_BRANCH, worktree_root, worktrees

from . import ENDING, SandboxError, connectors, job, seeds
from .connectors import ROLES
from .stack import HELD_READY_SECONDS, Service, free_port, ready

if TYPE_CHECKING:
    from pathlib import Path

    from .accounts import Account
    from .connectors import Role

RUNS_FOLDER: Final = "sandbox.runs"
RELEASES_FOLDER: Final = "connector-releases"
STEP_POLL_SECONDS: Final = 15
# Below the Windows dynamic ports reserved for WSL and Linux's ephemeral ports.
HELD_PORTS: Final = range(20_000, 30_000)
# An asked hold's own end: its stack's teardown, the fleet's next look, and its outputs' fetch.
END_SECONDS: Final = 180
# A cancelled job's end.
DOWN_SECONDS: Final = 300
# How long `down` waits for a session's teardown: both waits, with the connectors' forgetting and
# the results' copy around them.
TEARDOWN_SECONDS: Final = END_SECONDS + DOWN_SECONDS + 120
# A connector that stopped is started again, at most this often.
RESTART_SECONDS: Final = 15


@dataclass(frozen=True, slots=True)
class Run:
    folder: Path

    @classmethod
    def named(cls, name: str) -> Run:
        return cls(worktree_root(ROOT).parent / RUNS_FOLDER / name)

    @property
    def logs(self) -> Path:
        return self.folder / "logs"

    @property
    def stop_file(self) -> Path:
        return self.folder / "stop"

    def state(self) -> dict[str, object]:
        file = self.folder / "state.json"
        return dict(json.loads(file.read_text(encoding="utf-8"))) if file.is_file() else {}

    def update(self, **values: object) -> None:
        text = json.dumps(self.state() | values, indent=2)  # noqa: TID251 - read by the helpers
        temporary = self.folder / "state.json.tmp"
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(self.folder / "state.json")

    def connector(self, role: Role, account: Account) -> connectors.Connector:
        return connectors.Connector(
            connectors.label_of(account),
            self.connector_folder(role),
            self.logs / f"connector-{role}.log",
        )

    def connector_folder(self, role: Role) -> Path:
        return self.folder / "connectors" / role


@dataclass(frozen=True, slots=True)
class Session:
    """What `up` was asked for."""

    run: Run
    seed: str
    sources: job.Sources
    minutes: int
    connector_version: str
    browser_checkout: Path
    decides: str | None = None
    connector_build: Path | None = None
    """A checkout whose connector is built and run with Node, as a walk job's is (job_body.paired),
    instead of the published release: a candidate's own LLMs and agent programs."""


def releases() -> Path:
    return worktree_root(ROOT).parent / RELEASES_FOLDER


def current_release() -> str:
    return (releases() / "current").read_text(encoding="utf-8").strip()


def up(cli: str, session: Session, queue_minutes: int) -> int:
    """Hold a stack for walkers on this PC until `down` or its end; 0 when it was held."""
    run = session.run
    run.logs.mkdir(parents=True, exist_ok=True)
    supervisor = try_lock(run.folder / "supervisor.lock")
    if supervisor is None:
        message = (
            f"run {run.folder.name} is up already; `just sandbox down --run {run.folder.name}`"
        )
        raise SandboxError(message)
    with supervisor:
        run.stop_file.unlink(missing_ok=True)
        (run.folder / "OWNER.txt").write_text(
            "A held sandbox session (scripts/sandbox_runner/README.md): fictional accounts and "
            "data only. `just sandbox down` ends it; its owner removes the folder once the walks "
            "citing it are reported.\n",
            encoding="utf-8",
        )
        return held(cli, session, time.monotonic() + queue_minutes * 60)


class Stopped(Exception):  # noqa: N818 - `down` asked; the session ends
    """`down` asked the session to end before it was ready."""


def stop_if_asked(run: Run) -> None:
    if run.stop_file.exists():
        raise Stopped


@dataclass(slots=True)
class Started:
    """What a session has started so far, which its teardown ends whatever stopped it."""

    origin: str
    job_id: str | None = None
    forward: Service | None = None
    # The forward to the hold step's control port, which `ended` asks the hold to end on.
    control: Service | None = None
    control_port: int | None = None
    # How the connectors start: the published executable, or Node with a build's entry point.
    command: list[str] | None = None
    # Every connector that tried to pair, paired or not, so none keeps a key for the stack.
    attempted: dict[Role, connectors.Connector] = field(default_factory=dict)
    running: dict[Role, Service] = field(default_factory=dict)


def held_ports() -> tuple[int, int]:
    selected: list[int] = []
    for candidate in secrets.SystemRandom().sample(HELD_PORTS, len(HELD_PORTS)):
        try:
            port = free_port(candidate)
        except OSError:
            continue
        selected.append(port)
        if len(selected) == 2:
            return selected[0], selected[1]
    message = "no two free held sandbox ports in the relay range"
    raise SandboxError(message)


def held(cli: str, session: Session, queue_deadline: float) -> int:
    """Submit the held job, then everything up to `down` inside the teardown's protection, so a
    stop at any point (`down`, Ctrl-C, a failure) ends what was started so far."""
    run = session.run
    port, control_port = held_ports()
    started = Started(origin=f"http://127.0.0.1:{port}", control_port=control_port)
    try:
        spec = job.held_spec(
            session.seed,
            session.sources,
            port,
            control_port,
            minutes=session.minutes,
            decides=session.decides,
        )
        # The spec names the job, so a stop while it is submitted, or an answer that can't be
        # read, still cancels it.
        started.job_id = str(spec["id"])
        if (job_id := fleet.submit(cli, spec)) is None:
            message = "the fleet's coordinator can't be reached; nothing runs here instead"
            raise SandboxError(message)
        started.job_id = job_id
        run.update(
            phase="queued", job=job_id, origin=started.origin, commit=session.sources.app_commit,
            worktree=str(session.browser_checkout), seed=session.seed,
        )  # fmt: skip
        print(f"Submitted {job_id}; `fleet why {job_id}` says what it waits for.", flush=True)
        holding(cli, job_id, queue_deadline, run)
        copy_results(cli, job_id, run)
        for seed_file in seeds.SEED_FILES:
            if (run.folder / "job" / job_id / seed_file).is_file():
                shutil.copyfile(run.folder / "job" / job_id / seed_file, run.folder / seed_file)
        started.forward = forwarded(cli, job_id, port, session, "forward.log")
        started.control = forwarded(cli, job_id, control_port, session, "control-forward.log")
        answered(started.origin, started.forward, run)
        connected(session, started)
        run.update(phase="ready")
        print(f"READY {started.origin} (run folder {run.folder})", flush=True)
        supervise(run, started)
    except Stopped:
        print("`down` asked the session to end before it was ready.", flush=True)
    finally:
        ended(cli, run, started)
    return 0


def connected(session: Session, started: Started) -> None:
    """The published connector, or `connector_build`'s, paired and running, for each person the
    seed made."""
    held = session.run
    if session.connector_build is None:
        folder = held.folder / f"connector-{session.connector_version}"
        started.command = [str(connectors.extracted(releases(), session.connector_version, folder))]
    else:
        run([tool("npm"), "--prefix", "connector", "run", "build"], session.connector_build)
        entry = session.connector_build / "connector" / "dist" / "cli" / "main.js"
        started.command = [tool("node"), str(entry)]
    held.update(phase="pairing", connector_exe=started.command[-1])
    command = started.command
    checkout = shared_checkout()
    logins = connectors.dedicated_logins(connectors.logins_folder(checkout))
    wheels = [checkout / connectors.TOOL_WHEELS]
    if session.connector_build is not None:
        built = connectors.release_wheels(session.connector_build, held.folder / "tool-wheels")
        wheels.append(built)
    configuration = connectors.with_tool_wheels(connectors.CONFIGURATION, *wheels)
    for role, account in people(held).items():
        stop_if_asked(held)
        connector = held.connector(role, account)
        started.attempted[role] = connector
        connectors.prepared(connector, logins, configuration)
        connectors.pair(command, connector, started.origin, account)
        started.running[role] = connectors.started(command, connector, started.origin)


def ended(cli: str, run: Run, started: Started) -> None:
    """The connectors stopped and made to forget the stack, the forward stopped, the job
    cancelled and its results fetched."""
    run.update(phase="stopping")
    for service in started.running.values():
        service.stop()
    if started.command is not None:
        for role, connector in started.attempted.items():
            answer = connectors.forget(started.command, connector, started.origin)
            print(f"{role}'s connector forgot {started.origin}: {answer}")
    for role in ROLES:
        connectors.unlinked(run.connector_folder(role) / "data", connectors.LINKED_LOGINS)
    if started.forward is not None:
        started.forward.stop()
    job_state = "not submitted"
    if started.job_id is not None:
        job_state = held_ended(cli, started.job_id, started)
        copy_results(cli, started.job_id, run)
    if started.control is not None:
        started.control.stop()
    run.update(phase="down", job_state=job_state)
    run.stop_file.unlink(missing_ok=True)


def forwarded(cli: str, job_id: str, port: int, session: Session, log: str) -> Service:
    """This PC's `port` forwarded to the same port on the job's host, until the job's end or the
    session's minutes; its output into the run's `logs/<log>`."""
    deadline = str(session.minutes)
    argv = [cli, "forward", job_id, str(port), "--local", str(port), "--deadline", deadline]
    environment = dict(os.environ)
    if owner := fleet.owner():
        environment["FLEET_OWNER"] = owner
    return Service(argv, session.run.folder, environment, session.run.logs / log)


def held_ended(cli: str, job_id: str, started: Started) -> str:
    """The job's end state: the hold step asked to end itself, so the fleet fetches its outputs
    as its step lands, then waited for; cancelled (ended_job) when it can't be asked or hasn't
    ended within END_SECONDS."""
    control, port = started.control, started.control_port
    reachable = control is not None and control.running()
    if reachable and port is not None and asked_to_end(port, job_id):
        try:
            return fleet.wait(cli, job_id, time.monotonic() + END_SECONDS)["state"]
        except GateError as error:
            print(f"{job_id} was asked to end but has not ({error}); cancelling it", flush=True)
    return ended_job(cli, job_id)


def asked_to_end(port: int, job_id: str) -> bool:
    """Whether the hold step behind this PC's `port` answered the request to end, naming its job
    (held.end_requests)."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=10) as connection:
            connection.sendall(f"{job_id}\n".encode())
            return connection.makefile("rb").readline(len(ENDING)) == ENDING
    except OSError:
        return False


def holding(cli: str, job_id: str, deadline: float, run: Run) -> None:
    """Until the job's up step has ended and its hold step runs."""
    while time.monotonic() < deadline:
        stop_if_asked(run)
        status = json.loads(capture([cli, "status", job_id, "--json"]).stdout or "{}")
        state, step = status.get("state"), status.get("step")
        if state in {"done", "failed", "cancelled"}:
            message = f"{job_id} ended ({state}) before it held; see its up.json in the run folder"
            raise SandboxError(message)
        if state == "running" and isinstance(step, int) and step >= 2:
            return
        time.sleep(STEP_POLL_SECONDS)
    message = (
        f"{job_id} did not reach its hold step in time; it keeps its place (`fleet why {job_id}`)"
    )
    raise SandboxError(message)


def answered(origin: str, forward: Service, run: Run) -> None:
    """Until the held app answers through the forward."""
    deadline = time.monotonic() + HELD_READY_SECONDS
    while not ready(origin):
        stop_if_asked(run)
        if not forward.running():
            message = "the forward ended; see logs/forward.log"
            raise SandboxError(message)
        if time.monotonic() > deadline:
            message = f"the held app did not answer at {origin} within {HELD_READY_SECONDS} s"
            raise SandboxError(message)
        time.sleep(2)


def supervise(run: Run, started: Started) -> None:
    """Until `down`, or the forward's end, which comes with the job's; a connector that stopped
    starts again."""
    restarted: dict[Role, float] = {}
    command, forward = started.command, started.forward
    while command and forward and forward.running() and not run.stop_file.exists():
        for role, service in started.running.items():
            idle = time.monotonic() - restarted.get(role, 0.0)
            if not service.running() and idle > RESTART_SECONDS:
                connector = started.attempted[role]
                started.running[role] = connectors.started(command, connector, started.origin)
                restarted[role] = time.monotonic()
        time.sleep(5)


def ended_job(cli: str, job_id: str) -> str:
    """The job cancelled, if it still runs, and its end state once it has ended."""
    capture([cli, "cancel", job_id])
    try:
        return fleet.wait(cli, job_id, time.monotonic() + DOWN_SECONDS)["state"]
    except GateError as error:
        return f"not ended: {error}"


def copy_results(cli: str, job_id: str, run: Run) -> None:
    capture([cli, "results", job_id, "--to", str(run.folder / "job")])


def people(run: Run) -> dict[Role, Account]:
    """The seed's people by role, from the accounts the up step returned."""
    found = connectors.accounts_in(run.folder / seeds.ACCOUNTS_FILE)
    return {role: found[role] for role in ROLES if role in found}


def shared_checkout() -> Path:
    """The checkout on branch v2, which holds the dedicated agent logins (worktree_guards)."""
    found = [path for path, entry in worktrees(ROOT).items() if entry.branch == SHARED_BRANCH]
    if not found:
        message = "no worktree is on branch v2, so the dedicated agent logins have no place"
        raise SandboxError(message)
    return found[0]


def down(cli: str, run: Run) -> int:
    """Ask the session to end, and wait until it has; without one, cancel its job."""
    state = run.state()
    supervisor = try_lock(run.folder / "supervisor.lock")
    if supervisor is not None:
        with supervisor:
            if isinstance(job_id := state.get("job"), str):
                print(f"No session holds {run.folder.name}; its job: {ended_job(cli, job_id)}")
            return 0
    run.stop_file.write_text("stop", encoding="utf-8")
    deadline = time.monotonic() + TEARDOWN_SECONDS
    while run.state().get("phase") != "down":
        if time.monotonic() > deadline:
            message = f"the session did not end within {TEARDOWN_SECONDS} s; see {run.folder}"
            raise SandboxError(message)
        time.sleep(2)
    print(f"Down: {run.state().get('job_state')}; the job's logs are in {run.folder / 'job'}")
    return 0
