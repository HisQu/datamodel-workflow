"""A held stack outlives the command that asked for it (scripts/sandbox_runner/session.py
`taken_over`): a later `just sandbox up --run NAME` takes its job over, queued or serving, and
`down` ends it. The fleet is a stand-in; the job's control port is the real one (held.py)."""

from __future__ import annotations

import importlib
import subprocess
import threading
import time
from contextlib import ExitStack
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

sandbox_runner: ModuleType = importlib.import_module("sandbox_runner")
held: ModuleType = importlib.import_module("sandbox_runner.held")
job: ModuleType = importlib.import_module("sandbox_runner.job")
run_folder: ModuleType = importlib.import_module("sandbox_runner.run_folder")
session: ModuleType = importlib.import_module("sandbox_runner.session")
stack: ModuleType = importlib.import_module("sandbox_runner.stack")

SEEDED: Final = {"accounts.json": '{"lead": {"email": "lead@example.org"}}', "pages.json": "{}"}
COMMIT: Final = "a" * 40
SEED: Final = "staged:tests.e2e.fictional_world"


class FakeForward:
    """A `fleet forward`: this PC is the job's host here, so the ports need none."""

    def __init__(self, argv: list[str], *_: object) -> None:
        self.argv, self.stopped = argv, False

    def running(self) -> bool:
        return not self.stopped

    def stop(self) -> None:
        self.stopped = True


@dataclass
class FakeFleet:
    """The fleet as the session meets it: jobs with a state, moved on by `looks` (each `fleet
    status` takes the next). The job's host is this PC here, so its control port opens only as the
    session's forward reaches it, once the job `serves`."""

    exits: ExitStack
    jobs: dict[str, str] = field(default_factory=dict)
    specs: list[dict[str, object]] = field(default_factory=list)
    looks: list[str] = field(default_factory=list)
    cancelled: list[str] = field(default_factory=list)
    forwards: list[FakeForward] = field(default_factory=list)
    hold_ended: threading.Event | None = None
    serves: bool = True
    answers_submit: bool = True
    reachable: bool = True
    answers: bool = True
    confirms: bool = True

    def submit(self, _cli: str, spec: dict[str, object]) -> str:
        self.specs.append(spec)
        self.jobs[str(spec["id"])] = "queued"
        if not self.answers_submit:
            raise SystemExit
        return str(spec["id"])

    def call(self, *argv: str, timeout: float) -> subprocess.CompletedProcess[str]:
        verb, job_id = argv[1], argv[2]
        if not self.answers:
            raise subprocess.TimeoutExpired(argv, timeout)
        if not self.reachable:
            return subprocess.CompletedProcess(argv, 4, "", "the coordinator does not answer")
        if job_id not in self.jobs:
            return subprocess.CompletedProcess(argv, 1, "", f"no job {job_id}")
        if verb == "cancel" and self.confirms:
            self.cancelled.append(job_id)
            self.jobs[job_id] = "cancelled"
        if verb == "status" and self.looks:
            self.jobs[job_id] = self.looks.pop(0)
        return subprocess.CompletedProcess(
            argv, 0, compact_json_text({"state": self.jobs[job_id]}), ""
        )

    def serve(self) -> None:
        """The last submitted job's control port, as its step opens it."""
        steps = self.specs[-1]["steps"]
        assert isinstance(steps, list)
        control = held.taken(int(steps[0][steps[0].index("--control-port") + 1]))
        self.hold_ended = self.exits.enter_context(
            held.control_requests(control, str(self.specs[-1]["id"]), SEEDED)
        )

    def wait(self, _cli: str, job_id: str, _deadline: float) -> dict[str, str]:
        if self.confirms and self.hold_ended is not None and self.hold_ended.is_set():
            self.jobs[job_id] = "done"
        return {"state": self.jobs[job_id]}

    def forward(self, argv: list[str], *_: object) -> FakeForward:
        self.forwards.append(FakeForward(argv))
        if self.serves and self.hold_ended is None:
            self.serve()
        return self.forwards[-1]


@pytest.fixture
def fleet(monkeypatch: pytest.MonkeyPatch) -> object:
    with ExitStack() as exits:
        fake = FakeFleet(exits)
        monkeypatch.setattr(session.fleet, "call", fake.call)
        monkeypatch.setattr(session.fleet, "submit", fake.submit)
        monkeypatch.setattr(session.fleet, "wait", fake.wait)
        monkeypatch.setattr(session, "Service", fake.forward)
        monkeypatch.setattr(session, "JOB_POLL_SECONDS", 0)
        monkeypatch.setattr(session, "ready", lambda _origin: True)
        monkeypatch.setattr(session, "connected", lambda *_: None)
        monkeypatch.setattr(session, "supervise", lambda *_: None)
        monkeypatch.setattr(job, "shipped", lambda _sources: COMMIT)
        yield fake


@pytest.fixture
def asked_for(tmp_path: Path) -> object:
    """What `up --run review` asks for."""
    folder = tmp_path / "review"
    folder.mkdir()
    sources = job.Sources(tmp_path, COMMIT, COMMIT, None)
    return run_folder.Session(run_folder.Run(folder), SEED, sources, 45, "fixture", tmp_path)


def killed_after_submitting(fleet: FakeFleet, asked_for: object) -> str:
    """A first `up` killed outright once its job was submitted: nothing of it ran on."""
    started = session.Started(*session.held_ports())
    session.submitted("fleet", asked_for, started)
    return str(fleet.specs[-1]["id"])


def killed_while_submitting(fleet: FakeFleet, asked_for: object) -> str:
    """A first `up` killed after the fleet took its job, before it read the answer."""
    fleet.answers_submit = False
    with pytest.raises(SystemExit):
        killed_after_submitting(fleet, asked_for)
    fleet.answers_submit = True
    return str(fleet.specs[-1]["id"])


# Spec: the orchestrator, 27 Dec 2026 (#303): a stack whose first asking command was killed while
# the job was still queued is taken over by the same command asked again: the one job goes on, its
# seed's accounts arrive, and its end is the asked one, never a cancel.
@pytest.mark.parametrize("first", [killed_after_submitting, killed_while_submitting])
def test_a_second_up_takes_over_the_job_the_first_left(
    fleet: FakeFleet, asked_for: object, first: object
) -> None:
    job_id = first(fleet, asked_for)  # type: ignore[operator]
    assert fleet.cancelled == []
    fleet.looks = ["queued", "queued", "running"]

    # Its own --for is not the job's: the hold keeps the minutes it was asked for.
    assert session.up("fleet", replace(asked_for, minutes=5), 60) == 0  # type: ignore[type-var]

    run = asked_for.run  # type: ignore[attr-defined]
    assert [spec["id"] for spec in fleet.specs] == [job_id]
    assert {name: (run.folder / name).read_text() for name in SEEDED} == SEEDED
    assert run.state()["origin"].endswith(str(run.state()["port"]))
    assert all(forward.argv[-1] == "75" for forward in fleet.forwards)
    assert (fleet.cancelled, fleet.jobs[job_id]) == ([], "done")
    assert run.state()["phase"] == "down"


# Spec: the orchestrator, 27 Dec 2026: `up`'s own --deadline is its asker's "I stop waiting": the
# job still queued then is cancelled, so none starts later with nobody driving it, and the message
# says so.
def test_a_job_still_queued_at_the_askers_deadline_is_cancelled(
    fleet: FakeFleet, asked_for: object
) -> None:
    with pytest.raises(sandbox_runner.SandboxError, match="so it is cancelled"):
        session.up("fleet", asked_for, 0)

    ((job_id, state),) = fleet.jobs.items()
    assert (fleet.cancelled, state) == ([job_id], "cancelled")


# Spec: the same: a stack that serves already is taken over as well.
def test_a_second_up_takes_over_a_serving_stack(fleet: FakeFleet, asked_for: object) -> None:
    job_id = killed_after_submitting(fleet, asked_for)
    fleet.jobs[job_id] = "running"

    assert session.up("fleet", asked_for, 60) == 0

    assert (len(fleet.specs), fleet.cancelled) == (1, [])


# Spec: the held stack's threat model, 1 (27 Dec 2026): a job is never left with nobody able to end
# it. A take-over that can't be carried out touches nothing: no second job hides the first in the
# run's state, and the first is not cancelled; `down` still ends it.
@pytest.mark.parametrize("reason", ["seed", "commit", "owner", "port", "older", "unreachable"])
def test_a_refused_take_over_leaves_the_job_and_down_still_ends_it(
    fleet: FakeFleet, asked_for: object, monkeypatch: pytest.MonkeyPatch, reason: str
) -> None:
    job_id = killed_after_submitting(fleet, asked_for)
    run = asked_for.run  # type: ignore[attr-defined]
    again = asked_for
    with ExitStack() as exits:
        match reason:
            case "seed":
                again = replace(asked_for, seed="rg-texts")  # type: ignore[type-var]
            case "commit":
                other = job.Sources(run.folder, COMMIT, "b" * 40, None)
                again = replace(asked_for, sources=other)  # type: ignore[type-var]
            case "owner":  # the fleet forwards a job's ports to its owner only
                monkeypatch.setenv("FLEET_OWNER", "t3:another-thread")
            case "port":
                address = ("127.0.0.1", run.state()["port"])
                exits.enter_context(session.socket.create_server(address))
            case "older":
                state = {key: value for key, value in run.state().items() if key != "control_port"}
                (run.folder / "state.json").write_text(compact_json_text(state))
            case _:
                fleet.reachable = False
        with pytest.raises(sandbox_runner.SandboxError):
            session.up("fleet", again, 60)
    assert (len(fleet.specs), fleet.cancelled, run.state()["job"]) == (1, [], job_id)

    fleet.reachable = True
    assert session.down("fleet", run) == 0
    assert fleet.cancelled == [job_id]


# Spec: the same: `down` succeeds only once the fleet confirms the end. Until then the run keeps its
# job, so `down` can be asked again and an `up` takes the job over instead of starting a second. A
# fleet that takes the cancel and never answers is no different: the call ends at its own limit. Nor
# is one whose wait answers that the job still runs, its host not having confirmed the stop.
@pytest.mark.parametrize("fault", ["reachable", "answers", "confirms"])
def test_a_down_the_fleet_does_not_confirm_fails_and_keeps_the_job(
    fleet: FakeFleet, asked_for: object, fault: str
) -> None:
    job_id = killed_after_submitting(fleet, asked_for)
    run = asked_for.run  # type: ignore[attr-defined]
    setattr(fleet, fault, False)

    with pytest.raises(sandbox_runner.SandboxError, match=r"did not confirm.*down.*asks again"):
        session.down("fleet", run)

    assert (run.state()["job"], run.state()["phase"]) == (job_id, "queued")
    setattr(fleet, fault, True)
    fleet.looks = ["queued", "running"]
    assert session.up("fleet", asked_for, 60) == 0
    assert len(fleet.specs) == 1


# Spec: the same: an `up` asked to stop as it begins, before its job is submitted, ends that job.
def test_an_up_asked_to_stop_as_it_begins_leaves_no_job(
    fleet: FakeFleet, asked_for: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = asked_for.run  # type: ignore[attr-defined]
    run.update(phase="down", job_state="done", job="dmw-sandbox-held-last")
    answer = fleet.call

    def look(*argv: str, timeout: float) -> subprocess.CompletedProcess[str]:
        if not fleet.specs:
            run.ask_to_stop()
        return answer(*argv, timeout=timeout)

    monkeypatch.setattr(session.fleet, "call", look)

    assert session.up("fleet", asked_for, 60) == 0

    assert list(fleet.jobs.values()) == ["cancelled"]


# Spec: the same, the order review round 2 found: a new `up` of an ended run takes the run, a `down`
# comes before it has written anything, then it submits its job. The state still names the last
# session's end then, so `down` goes by the run being let go, and ends the new job.
def test_down_never_takes_the_last_sessions_end_for_a_new_ones(
    fleet: FakeFleet, asked_for: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = asked_for.run  # type: ignore[attr-defined]
    run.update(phase="down", job_state="done", job="dmw-sandbox-held-last")
    new_up = session.try_lock(run.folder / "supervisor.lock")

    def goes_on(_seconds: float) -> None:
        assert run.stop_file.exists()
        killed_after_submitting(fleet, asked_for)
        new_up.close()

    monkeypatch.setattr(session, "time", SimpleNamespace(monotonic=time.monotonic, sleep=goes_on))

    assert session.down("fleet", run) == 0

    assert list(fleet.jobs.values()) == ["cancelled"]


# Spec: the same: whatever fails as the session stops what runs on this PC, the job's end is still
# asked for, and the failure is reported, also when the fleet then doesn't confirm that end.
@pytest.mark.parametrize(("confirms", "phase"), [(True, "down"), (False, "stopping")])
def test_the_job_is_ended_though_a_forward_does_not_stop(
    fleet: FakeFleet,
    asked_for: object,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *,
    confirms: bool,
    phase: str,
) -> None:
    def stuck() -> None:
        message = "the forward does not stop"
        raise subprocess.SubprocessError(message)

    fleet.confirms, fleet.looks = confirms, ["running"]
    monkeypatch.setattr(
        session, "supervise", lambda _, started: monkeypatch.setattr(started.forward, "stop", stuck)
    )

    with pytest.raises(subprocess.SubprocessError if confirms else sandbox_runner.SandboxError):
        session.up("fleet", asked_for, 60)

    assert "the forward does not stop" in capsys.readouterr().out
    assert (fleet.hold_ended or threading.Event()).is_set()
    assert asked_for.run.state()["phase"] == phase  # type: ignore[attr-defined]


# Spec: the same: a look the fleet does not answer says nothing of the job. A stack that seeds is
# not cancelled for it once the queue's deadline is past, and its 30 minutes to get up go on.
def test_an_unread_look_neither_cancels_a_seeding_stack_nor_gives_it_more_time(
    fleet: FakeFleet, asked_for: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    killed_after_submitting(fleet, asked_for)
    started = session.taken_over("fleet", asked_for)
    fleet.serves, fleet.looks = False, ["running"] * 20
    clock = SimpleNamespace(seconds=0.0)

    def sleep(_seconds: float) -> None:
        clock.seconds += 300
        fleet.reachable = not fleet.reachable

    fake_time = SimpleNamespace(monotonic=lambda: clock.seconds, sleep=sleep)
    monkeypatch.setattr(session, "time", fake_time)
    monkeypatch.setattr(session, "seed_answered", lambda _started: None)

    with pytest.raises(sandbox_runner.SandboxError, match="did not serve within 30 minutes"):
        session.serving("fleet", asked_for, started, 0)

    assert 30 * 60 < clock.seconds <= 30 * 60 + session.END_SECONDS + 300


# Spec: the orchestrator, 27 Dec 2026: a `down` before the fleet has the job of a killed submission
# says that it found none, and asked again it ends the job that arrived meanwhile.
def test_down_asked_again_ends_a_job_that_arrived_late(
    fleet: FakeFleet, asked_for: object, capsys: pytest.CaptureFixture[str]
) -> None:
    job_id = killed_after_submitting(fleet, asked_for)
    run = asked_for.run  # type: ignore[attr-defined]
    del fleet.jobs[job_id]

    assert session.down("fleet", run) == 0
    assert "not known to the fleet" in capsys.readouterr().out

    fleet.jobs[job_id] = "queued"
    assert session.down("fleet", run) == 0
    assert fleet.jobs[job_id] == "cancelled"


# Spec: the same: only a recorded end is one. Versions before 27 Dec 2026 also wrote "down" for a
# job whose end the fleet had not confirmed: `down` asks the fleet about such a run.
def test_down_asks_the_fleet_about_an_unconfirmed_end(fleet: FakeFleet, asked_for: object) -> None:
    job_id = killed_after_submitting(fleet, asked_for)
    run = asked_for.run  # type: ignore[attr-defined]
    run.update(phase="down", job_state="not ended: the fleet did not answer")

    assert session.down("fleet", run) == 0

    assert (fleet.cancelled, run.state()["job_state"]) == ([job_id], "cancelled")


# Spec: the same: a `down` asked while the connectors pair ends the session before it says READY.
def test_a_down_during_the_last_steps_is_seen_before_ready(
    fleet: FakeFleet,
    asked_for: object,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fleet.looks = ["running"]
    monkeypatch.setattr(session, "connected", lambda asked, _: asked.run.stop_file.touch())

    assert session.up("fleet", asked_for, 60) == 0

    assert "READY" not in capsys.readouterr().out
    assert list(fleet.jobs.values()) == ["done"]


# Spec: the same: a run whose job has ended, or whose submission never reached the fleet, starts a
# new one.
@pytest.mark.parametrize("before", ["done", "failed", "cancelled", None])
def test_up_submits_a_new_job_when_the_runs_last_one_is_over(
    fleet: FakeFleet, asked_for: object, before: str | None
) -> None:
    job_id = killed_after_submitting(fleet, asked_for)
    if before is None:
        del fleet.jobs[job_id]
    else:
        fleet.jobs[job_id] = before
    # The first look at the run's old job, when the fleet has it, then the new one's.
    fleet.looks = [*([before] if before else []), "running"]

    assert session.up("fleet", asked_for, 60) == 0

    first, second = (str(spec["id"]) for spec in fleet.specs)
    assert first == job_id
    assert asked_for.run.state()["job"] == second != first  # type: ignore[attr-defined]


# Spec: the design note, 27 Dec 2026: the session waits until the held step serves: through a
# control forward that ended, a coordinator that did not answer once, and a job the fleet stopped
# and queued again. A job that ended first fails the wait, naming its state.
def test_the_wait_goes_on_until_the_stack_serves(
    fleet: FakeFleet, asked_for: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    killed_after_submitting(fleet, asked_for)
    started = session.taken_over("fleet", asked_for)
    fleet.serves = False  # it runs, and does not listen yet
    fleet.looks = ["running", "queued", "running", "running"]
    looked = 0
    answer = fleet.call

    def look(*argv: str, timeout: float) -> subprocess.CompletedProcess[str]:
        nonlocal looked
        looked += 1
        fleet.reachable = looked != 2
        if looked == 4:
            fleet.forwards[-1].stop()
        if looked == 5:
            fleet.serve()
        return answer(*argv, timeout=timeout)

    monkeypatch.setattr(session.fleet, "call", look)
    seed = session.serving("fleet", asked_for, started, session.time.monotonic() + 60)

    assert (seed, looked, len(fleet.forwards)) == (SEEDED, 5, 2)

    fleet.looks = ["failed"]
    with pytest.raises(sandbox_runner.SandboxError, match="ended \\(failed\\) before it served"):
        session.serving("fleet", asked_for, started, session.time.monotonic() + 60)


# Spec: the same threat model: `down` asked while a session is killed without ending its job ends
# that job itself, and does not wait for the gone session.
def test_down_ends_the_job_of_a_session_that_goes_meanwhile(
    fleet: FakeFleet, asked_for: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    job_id = killed_after_submitting(fleet, asked_for)
    run = asked_for.run  # type: ignore[attr-defined]
    supervisor = session.try_lock(run.folder / "supervisor.lock")
    monkeypatch.setattr(session.time, "sleep", lambda _seconds: supervisor.close())

    assert session.down("fleet", run) == 0

    assert fleet.cancelled == [job_id]


# Spec: the same: `down` and the walk helpers read the state while the session writes it, and `down`
# asks for the stop while the session clears it. Windows refuses the use of an open file in that
# instant; the session waits it out, since failing there would leave its job running (seen when a
# `down` met a starting `up`, 27 Dec 2026).
def test_the_runs_files_are_used_though_another_command_has_them_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = run_folder.Run(tmp_path)
    run.update(phase="queued")
    run.ask_to_stop()
    for file, use in (
        (tmp_path / "state.json", lambda: run.update(phase="ready")),
        (run.stop_file, run.clear_stop),
    ):
        with file.open(encoding="utf-8") as other:
            waited = SimpleNamespace(sleep=lambda _, other=other: other.close())
            monkeypatch.setattr(run_folder, "time", waited)
            use()

    assert (run.state(), run.stop_file.exists()) == ({"phase": "ready"}, False)
