"""A held stack's end (scripts/sandbox_runner/session.py `ended`, held.py `control_requests`):
`down` asks the held step to end itself, so its outputs, its server log among them, land through
the fleet's fetch after a step. A cancelled step's outputs are released unfetched (fleet steps.rs,
tick.rs), which lost the hold's server log of b88's trial 2. A step that can't be asked, or doesn't
end in time, is cancelled as before."""

from __future__ import annotations

import importlib
import signal
import socket
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from collections.abc import Iterator
    from types import ModuleType

sandbox_runner: ModuleType = importlib.import_module("sandbox_runner")
held: ModuleType = importlib.import_module("sandbox_runner.held")
session: ModuleType = importlib.import_module("sandbox_runner.session")
stack: ModuleType = importlib.import_module("sandbox_runner.stack")
job: ModuleType = importlib.import_module("sandbox_runner.job")
cli: ModuleType = importlib.import_module("sandbox_runner.cli")
common: ModuleType = importlib.import_module("gate_runner.common")
run_folder: ModuleType = importlib.import_module("sandbox_runner.run_folder")

JOB: Final = "dmw-sandbox-held-aaaaaaaa-0001"
KEY: Final = "fictional-key"
SEEDED: Final = {"accounts.json": '{"lead": {}}', "pages.json": "{}"}


class FakeService:
    """A forward as the session holds it: running until stopped."""

    def __init__(self) -> None:
        self.stopped = False

    def running(self) -> bool:
        return not self.stopped

    def stop(self) -> None:
        self.stopped = True


def started_with(port: int, control: FakeService | None = None) -> object:
    return session.Started(
        port=1,
        control_port=port,
        key=KEY,
        job_id=JOB,
        forward=FakeService(),
        control=control or FakeService(),
    )


def fleet_calls(monkeypatch: pytest.MonkeyPatch, wait: object) -> list[list[str]]:
    """The fleet CLI calls the teardown makes (`cancel`, `results`), recorded; `wait` as given."""
    calls: list[list[str]] = []
    monkeypatch.setattr(session, "capture", lambda argv, **_: calls.append(list(argv)))
    monkeypatch.setattr(session.fleet, "wait", wait)
    return calls


# Spec: the orchestrator, 4 Nov 2026 (b88's trial 2 lost the hold's server log): `sandbox down`
# brings back the server log of the whole hold through the runner's existing results path. The
# fleet fetches a step's outputs when the step ends by itself, so `down` asks the hold step to end,
# waits for the job's own end, and fetches its results; it cancels nothing.
def test_down_asks_the_hold_step_to_end_itself_and_fetches_its_results(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = run_folder.Run(tmp_path)
    port = stack.free_port()
    with held.control_requests(port, KEY, SEEDED) as ended:

        def wait(_cli: str, job_id: str, _deadline: float) -> dict[str, str]:
            assert job_id == JOB
            if not ended.is_set():
                message = "still holding"
                raise common.GateError(message)
            return {"state": "done"}

        calls = fleet_calls(monkeypatch, wait)
        control = FakeService()
        session.ended("fleet", run, started_with(port, control))

    assert ended.is_set()
    assert ["fleet", "cancel", JOB] not in calls
    assert calls[-1][:3] == ["fleet", "results", JOB]
    assert run.state()["job_state"] == "done"
    assert control.stopped


# Spec: the same brief; the job never outlives the session's teardown. A hold step that doesn't
# answer (its control forward or listener gone) is cancelled, then its results fetched, as before.
def test_a_hold_step_that_does_not_answer_is_cancelled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = run_folder.Run(tmp_path)
    calls = fleet_calls(monkeypatch, lambda *_: {"state": "cancelled"})

    session.ended("fleet", run, started_with(stack.free_port()))

    assert ["fleet", "cancel", JOB] in calls
    assert calls[-1][:3] == ["fleet", "results", JOB]
    assert run.state()["job_state"] == "cancelled"


# Spec: the same brief: a hold step asked to end that hasn't ended within the teardown's wait is
# cancelled, then its results fetched.
def test_a_hold_step_that_does_not_end_in_time_is_cancelled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = run_folder.Run(tmp_path)
    port = stack.free_port()
    timed_out: Exception = common.GateError("did not end before the deadline")
    answers: Iterator[Exception | dict[str, str]] = iter([timed_out, {"state": "cancelled"}])

    def wait(*_: object) -> dict[str, str]:
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    with held.control_requests(port, KEY, SEEDED):
        calls = fleet_calls(monkeypatch, wait)
        session.ended("fleet", run, started_with(port))

    assert ["fleet", "cancel", JOB] in calls
    assert run.state()["job_state"] == "cancelled"


class RecordedReplies:
    """A request's connection that records each answer, and whether the hold's end was already
    set when it went out."""

    def __init__(self, ended: threading.Event) -> None:
        self.ended = ended
        self.sent: list[tuple[bytes, bool]] = []

    def sendall(self, data: bytes, /) -> None:
        self.sent.append((data, self.ended.is_set()))


# Spec: the race fix's invariant 1 (4 Nov): the hold step answers ENDING only once its end is
# set, so a session that has read the answer finds the hold ending. The badge coder's gate on
# origin/v2 failed when `down` read ENDING before the hold step had set its end.
def test_the_hold_answers_ending_only_once_its_end_is_set() -> None:
    ended = threading.Event()
    connection = RecordedReplies(ended)

    held.answer_request(connection, f"{KEY} end\n".encode(), KEY, SEEDED, ended)

    assert connection.sent == [(sandbox_runner.ENDING, True)]


class GoneReplies:
    """A request's connection whose session has gone: the answer can't be sent."""

    def sendall(self, data: bytes, /) -> None:
        raise ConnectionResetError(data)


# Spec: the race fix's invariant 2 (4 Nov): a request with the run's key ends the hold even if its
# answer can't be sent; the session, getting no answer, cancels as before.
def test_a_request_with_the_key_ends_the_hold_even_if_the_answer_fails() -> None:
    ended = threading.Event()

    with pytest.raises(ConnectionResetError):
        held.answer_request(GoneReplies(), f"{KEY} end\n".encode(), KEY, SEEDED, ended)

    assert ended.is_set()


# Spec: the design note's attack A3 and the held stack's threat model (27 Dec 2026): the control
# port obeys and tells only the job's own session. A line without the run's key, the job's id
# included, which others can read, gets no answer and ends nothing; the listener is gone once the
# hold ends.
@pytest.mark.parametrize(
    "line", ["someone-else end", f"{JOB} end", f"{JOB} seed", "end", " seed", ""]
)
def test_the_control_port_answers_only_the_runs_key(line: str) -> None:
    port = stack.free_port()
    with held.control_requests(port, KEY, SEEDED) as ended:
        with socket.create_connection(("127.0.0.1", port), timeout=5) as stray:
            stray.sendall(f"{line}\n".encode())
            assert stray.recv(64) == b""
        assert not ended.is_set()
        assert session.asked(started_with(port), sandbox_runner.END) == sandbox_runner.ENDING
        assert ended.wait(5)
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", port), timeout=10).close()


# Spec: `just sandbox down --run NAME` and the held job's step, as held_spec writes it, are
# commands the sandbox CLI takes (Sol r1 S1: a step parser overwrote the CLI's own, and every
# command failed to parse).
def test_the_cli_takes_down_and_the_held_step_it_submits() -> None:
    assert cli.parser().parse_args(["down", "--run", "r1"]).run == "r1"
    sources = job.Sources(Path(), "a" * 40, "a" * 40, None)
    spec = job.held_spec("rg-texts", sources, 18080, 18081, key="fictional", minutes=30)
    (step,) = spec["steps"]
    options = cli.parser().parse_args(step[step.index("scripts/sandbox.py") + 1 :])
    assert (options.port, options.control_port, options.minutes) == (18080, 18081, 30)


# Spec: the orchestrator, 27 Dec 2026: a stack is held at most 90 minutes, which with the 30 it may
# take to get up are the 120 the fleet lets a step run; `up` refuses more and says why.
def test_up_refuses_a_hold_past_ninety_minutes_and_says_why(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.parser().parse_args(["up", "--run", "r1", "--for", "90"]).minutes == 90
    with pytest.raises(SystemExit):
        cli.parser().parse_args(["up", "--run", "r1", "--for", "91"])
    said = " ".join(capsys.readouterr().err.split())
    assert "1 to 90 minutes" in said
    assert "120 at most" in said


# Spec: job_body.stop_job: the first stop unwinds the step and every later one is ignored, so its
# teardown runs to its end. A hold that `down` ended is that first stop (Sol r1 S2: its deadline's
# alarm could otherwise cut the stack's teardown and the server log's last lines).
def test_a_hold_that_down_ended_ignores_later_stops_through_its_teardown() -> None:
    before = signal.getsignal(signal.SIGTERM)
    ended = threading.Event()
    ended.set()
    try:
        assert held.held_until(ended) == "down"
        assert signal.getsignal(signal.SIGTERM) == signal.SIG_IGN
    finally:
        signal.signal(signal.SIGTERM, before)


# Spec: `down` returns once its session has ended, however long the teardown's own bounded waits
# take: the asked hold's end, then the cancel after it (Sol r1 S3: `down` gave up at 300 s while
# the teardown could still be waiting).
def test_down_waits_through_the_longest_teardown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = run_folder.Run(tmp_path)
    run.update(phase="stopping")
    longest = session.END_SECONDS + session.DOWN_SECONDS
    clock = [0.0]

    def sleep(seconds: float) -> None:
        clock[0] += seconds
        if clock[0] >= longest:
            run.update(phase="down", job_state="cancelled")

    monkeypatch.setattr(session, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=sleep))
    monkeypatch.setattr(session, "try_lock", lambda _path: None)  # a session holds the run

    # Spec: P9b: unrelated stdlib sleepers cannot advance this teardown's clock.
    time.sleep(0.001)
    assert clock[0] == 0

    assert session.down("fleet", run) == 0


# Spec: the held stack as one step (27 Dec 2026): the session learns only on the control port that
# the stack serves, so a host that has taken the port fails the step, which then tears down,
# instead of holding a stack nobody can reach.
def test_a_taken_control_port_fails_the_step() -> None:
    with socket.create_server(("127.0.0.1", 0)) as taken:
        port = int(taken.getsockname()[1])
        with (
            pytest.raises(sandbox_runner.SandboxError, match="is taken"),
            held.control_requests(port, KEY, SEEDED),
        ):
            pytest.fail("the hold began without its control port")
