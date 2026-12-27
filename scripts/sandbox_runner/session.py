# ruff: noqa: T201
"""A held stack's session on the asking PC: `just sandbox up` and `down`.

`up` submits a held job (held.py) on a free port of this PC and waits until the job answers on
its control port, which says that the stack serves and brings the seed's accounts. It forwards the
web port too (`fleet forward`, which ends with the job), pairs and runs the walkers' connectors
(connectors.py), and keeps them running until `down`, the job's end or the forward's. Run it as a
background task: it stays in the foreground until then. Whatever ended it, the connectors forget
the stack, the forward stops, the held step is asked to end itself on its control port, so the
fleet fetches its outputs, and the job is cancelled only when it can't be asked or doesn't end
in time (a cancelled step's outputs are released unfetched). The job's logs then come back into
the run folder, its server.log through the hold's end among them.

The job outlives an `up` that was killed: the run's state names the job and its ports from before
it is submitted, so a later `up --run NAME` takes it over, waiting or serving, and `down` ends it.
An `up` whose `--deadline` passes while the job is still queued cancels it.

The run folder, `.local/sandbox.runs/<run>/` beside the shared checkout, has the layout the walk
helpers read: state.json (origin, worktree, connector_exe, phase, job), accounts.json,
connectors/<role>/, logs/ (connector-<role>.log, forward.log, control-forward.log), and job/<id>/
(the job's results at the end: held.json, logs/server.log and web.log)."""

from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import time
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Final

from gate_runner import fleet
from gate_runner.common import COORDINATOR_UNREACHABLE, ROOT, GateError, run, tool
from gate_runner.snapshot import try_lock
from worktree_guards import SHARED_BRANCH, worktree_root, worktrees

from . import END, ENDING, SEED, SandboxError, connectors, job, seeds
from .connectors import ROLES
from .stack import HELD_READY_SECONDS, Service, free_port, ready

if TYPE_CHECKING:
    from pathlib import Path

    from .accounts import Account
    from .connectors import Role
    from .run_folder import Run, Session

RELEASES_FOLDER: Final = "connector-releases"
JOB_POLL_SECONDS: Final = 15
# A fleet call's own bounds: a question or a cancel, and the fetch of a job's results.
CALL_SECONDS: Final = 60
RESULTS_SECONDS: Final = 300
# A job's states that are its end (`fleet status`).
ENDED_STATES: Final = frozenset({"done", "failed", "cancelled"})
# What the fleet answers about a job it never got, with exit 1.
UNKNOWN_JOB: Final = "no job "
# The seed's files, as one line of the control port's answer: accounts and page addresses.
ANSWER_BYTES: Final = 1 << 20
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
        # First, so a `down` that comes now waits for this session, not for the last one's end.
        run.update(phase="starting")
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

    port: int
    control_port: int
    job_id: str | None = None
    forward: Service | None = None
    # The forward to the control port, on which the step says that it serves and is asked to end.
    control: Service | None = None
    # How the connectors start: the published executable, or Node with a build's entry point.
    command: list[str] | None = None
    # Every connector that tried to pair, paired or not, so none keeps a key for the stack.
    attempted: dict[Role, connectors.Connector] = field(default_factory=dict)
    running: dict[Role, Service] = field(default_factory=dict)

    @property
    def origin(self) -> str:
        return f"http://127.0.0.1:{self.port}"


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
    """The run's held job, an earlier `up`'s or a new one, then everything up to `down` inside the
    teardown's protection, so a stop at any point (`down`, Ctrl-C, a failure, `queue_deadline` with
    the job still queued) ends what was started so far."""
    run = session.run
    if (started := taken_over(cli, session)) is not None:
        session = replace(session, minutes=int(str(run.state()["minutes"])))
        print(f"Taking over {started.job_id}, held for {session.minutes} minutes.", flush=True)
    else:
        started = Started(*held_ports())
    try:
        if started.job_id is None:
            submitted(cli, session, started)
        run.update(worktree=str(session.browser_checkout))
        seed = serving(cli, session, started, queue_deadline)
        stop_if_asked(run)
        for name in seeds.SEED_FILES:
            if name in seed:
                (run.folder / name).write_bytes(seed[name].encode())
        started.forward = forwarded(cli, str(started.job_id), started.port, session, "forward.log")
        answered(started.origin, started.forward, run)
        connected(session, started)
        stop_if_asked(run)
        run.update(phase="ready")
        print(f"READY {started.origin} (run folder {run.folder})", flush=True)
        supervise(run, started)
    except Stopped:
        print("`down` asked the session to end before it was ready.", flush=True)
    finally:
        ended(cli, run, started)
    return 0


def submitted(cli: str, session: Session, started: Started) -> None:
    """The held job, submitted. The run's state names it first, with all a later `up` or `down`
    needs, so no end of this command, however sudden, leaves a job that nobody can reach."""
    spec = job.held_spec(
        session.seed,
        session.sources,
        started.port,
        started.control_port,
        minutes=session.minutes,
        decides=session.decides,
    )
    started.job_id = str(spec["id"])
    session.run.update(
        phase="submitting", job=started.job_id, origin=started.origin, port=started.port,
        control_port=started.control_port, minutes=session.minutes, seed=session.seed,
        commit=session.sources.app_commit, owner=fleet.owner(),
    )  # fmt: skip
    if (job_id := fleet.submit(cli, spec)) is None:
        message = "the fleet's coordinator can't be reached; nothing runs here instead"
        raise SandboxError(message)
    started.job_id = job_id
    session.run.update(phase="queued", job=job_id)
    print(f"Submitted {job_id}; `fleet why {job_id}` says what it waits for.", flush=True)


def taken_over(cli: str, session: Session) -> Started | None:
    """The run's job, when an earlier `up` left one that has not ended; None when a new one is to
    be submitted. Refused, with the job left as it is, when something is in the way (obstacle)."""
    name, state = session.run.folder.name, session.run.state()
    job_id = state.get("job")
    if not isinstance(job_id, str) or fleet_state(cli, job_id) in {None, *ENDED_STATES}:
        return None
    if (why := obstacle(session, state)) is not None:
        message = f"run {name} holds {job_id}, {why}; `just sandbox down --run {name}` ends it"
        raise SandboxError(message)
    return Started(int(str(state["port"])), int(str(state["control_port"])), job_id=job_id)


def obstacle(session: Session, state: dict[str, object]) -> str | None:
    """What keeps `session` from taking over the job `state` names: another stack asked for, another
    owner (the fleet forwards a job's ports to its owner only), or a port of it in use here."""
    if "control_port" not in state:
        return "an older version's"
    if (state["seed"], state["commit"]) != (session.seed, session.sources.app_commit):
        return f"another stack: `--seed {state['seed']} --commit {state['commit']}` takes it over"
    if state["owner"] != fleet.owner():
        return f"which {state['owner']} asked for, and only its owner can take it over"
    for port in (state["port"], state["control_port"]):
        try:
            free_port(int(str(port)))
        except OSError:
            left = "perhaps by a forward the earlier `up` left running: stop that and ask again"
            return f"whose port {port} is in use on this PC, {left}"
    return None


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
    cancelled and its results fetched. The run is down only once the fleet confirms the job's end;
    until then its state keeps the job, for the next `down` or `up`."""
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
    try:
        if started.job_id is not None:
            job_state = held_ended(cli, started.job_id, started)
            copy_results(cli, started.job_id, run)
    finally:
        if started.control is not None:
            started.control.stop()
    run.update(phase="down", job_state=job_state)
    run.stop_file.unlink(missing_ok=True)


def forwarded(cli: str, job_id: str, port: int, session: Session, log: str) -> Service:
    """This PC's `port` forwarded to the same port on the job's host, until the job's end, at
    most as long as its step may run; its output into the run's `logs/<log>`."""
    deadline = str(job.HELD_UP_MINUTES + session.minutes)
    argv = [cli, "forward", job_id, str(port), "--local", str(port), "--deadline", deadline]
    environment = dict(os.environ)
    if owner := fleet.owner():
        environment["FLEET_OWNER"] = owner
    return Service(argv, session.run.folder, environment, session.run.logs / log)


def held_ended(cli: str, job_id: str, started: Started) -> str:
    """The job's end state: the held step asked to end itself, so the fleet fetches its outputs
    as its step lands, then waited for; cancelled (ended_job) when it can't be asked or hasn't
    ended within END_SECONDS."""
    reachable = started.control is not None and started.control.running()
    if reachable and asked(started, END) == ENDING:
        try:
            return fleet.wait(cli, job_id, time.monotonic() + END_SECONDS)["state"]
        except GateError as error:
            print(f"{job_id} was asked to end but has not ({error}); cancelling it", flush=True)
    return ended_job(cli, job_id)


def asked(started: Started, word: bytes) -> bytes:
    """The held step's answer to `word` on its control port (held.answer_request), through the
    control forward; empty when nothing listens there yet, or any more."""
    try:
        with socket.create_connection(("127.0.0.1", started.control_port), timeout=10) as asking:
            asking.sendall(f"{started.job_id} ".encode() + word + b"\n")
            return asking.makefile("rb").readline(ANSWER_BYTES)
    except OSError:
        return b""


def seed_answered(started: Started) -> dict[str, str] | None:
    """The seed's files by name from the held step's answer to SEED; None for no answer and for any
    that is not this job's in its one form (held.answer_request), as another program's would be."""
    try:
        said = json.loads(asked(started, SEED))
    except ValueError:
        return None
    if not isinstance(said, dict) or said.get("job") != started.job_id:
        return None
    seed = said.get("seed")
    return {str(k): str(v) for k, v in seed.items()} if isinstance(seed, dict) else None


def serving(cli: str, session: Session, started: Started, queue_deadline: float) -> dict[str, str]:
    """The seed's files by name, once the held step serves: until then its control port gives no
    answer. The control forward is opened as the job runs, and again when it ended or the job was
    queued again."""
    run, job_id, up_deadline = session.run, str(started.job_id), None
    while True:
        stop_if_asked(run)
        try:
            state = fleet_state(cli, job_id)
        except SandboxError as error:  # the coordinator may be back at the next look
            print(f"  {error}", flush=True)
            state = "unread"
        if state is None or state in ENDED_STATES:
            message = f"{job_id} ended ({state or 'the fleet has no such job'}) before it served; "
            message += "see its held.json in the run folder"
            raise SandboxError(message)
        if state == "running":
            up_deadline = up_deadline or time.monotonic() + job.HELD_UP_MINUTES * 60 + END_SECONDS
            if started.control is None or not started.control.running():
                port = started.control_port
                started.control = forwarded(cli, job_id, port, session, "control-forward.log")
            if (seed := seed_answered(started)) is not None:
                return seed
            if time.monotonic() > up_deadline:
                message = f"{job_id} runs but did not serve within {job.HELD_UP_MINUTES} minutes"
                raise SandboxError(message)
        else:
            up_deadline = None
            if time.monotonic() > queue_deadline:
                message = f"{job_id} did not run within this command's --deadline, so it is "
                message += "cancelled; ask again with a longer one"
                raise SandboxError(message)
        time.sleep(JOB_POLL_SECONDS)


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
    """Ask the session to end, and wait until it has; without one, cancel its job. A session that
    is killed meanwhile leaves its job to this command too."""
    if ended_without_session(cli, run):
        return 0
    deadline = time.monotonic() + TEARDOWN_SECONDS
    while run.state().get("phase") != "down":
        # Each time: a session that just started clears what an earlier one was asked.
        run.stop_file.write_text("stop", encoding="utf-8")
        if time.monotonic() > deadline:
            message = f"the session did not end within {TEARDOWN_SECONDS} s; see {run.folder}"
            raise SandboxError(message)
        time.sleep(2)
        if run.state().get("phase") != "down" and ended_without_session(cli, run):
            return 0
    print(f"Down: {run.state().get('job_state')}; the job's logs are in {run.folder / 'job'}")
    return 0


def ended_without_session(cli: str, run: Run) -> bool:
    """Whether no session holds the run; its job, if it has one, is cancelled then."""
    supervisor = try_lock(run.folder / "supervisor.lock")
    if supervisor is None:
        return False
    with supervisor:
        if isinstance(job_id := run.state().get("job"), str):
            run.update(phase="down", job_state=ended_job(cli, job_id))
            print(f"No session holds {run.folder.name}; its job: {run.state()['job_state']}")
    return True
