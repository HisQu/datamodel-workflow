"""A held stack's end (scripts/sandbox_runner/session.py `ended`, held.py `control_requests`):
`down` asks the held step to end itself, so its outputs, its server log among them, land through
the fleet's fetch after a step. A cancelled step's outputs are released unfetched (fleet steps.rs,
tick.rs), which lost the hold's server log of b88's trial 2. A step that can't be asked, or doesn't
end in time, is cancelled as before."""

from __future__ import annotations

import importlib
import signal
import socket
import subprocess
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
        job_id=JOB,
        forward=FakeService(),
        control=control or FakeService(),
    )


def fleet_calls(monkeypatch: pytest.MonkeyPatch, wait: object) -> list[list[str]]:
    """The fleet CLI calls the teardown makes (`cancel`, `results`), recorded; `wait` as given."""
    calls: list[list[str]] = []

    def call(*argv: str, timeout: float) -> subprocess.CompletedProcess[str]:
        assert timeout > 0
        calls.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, '{"state": "running"}', "")

    monkeypatch.setattr(session.fleet, "call", call)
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
    with held.control_requests(held.taken(port), JOB, SEEDED) as ended:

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

    with held.control_requests(held.taken(port), JOB, SEEDED):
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

    held.answer_request(connection, f"{JOB} end\n".encode(), JOB, SEEDED, ended)

    assert connection.sent == [(sandbox_runner.ENDING, True)]


class GoneReplies:
    """A request's connection whose session has gone: the answer can't be sent."""

    def sendall(self, data: bytes, /) -> None:
        raise ConnectionResetError(data)


# Spec: the race fix's invariant 2 (4 Nov): a request naming the job ends the hold even if its
# answer can't be sent; the session, getting no answer, cancels as before.
def test_a_request_naming_the_job_ends_the_hold_even_if_the_answer_fails() -> None:
    ended = threading.Event()

    with pytest.raises(ConnectionResetError):
        held.answer_request(GoneReplies(), f"{JOB} end\n".encode(), JOB, SEEDED, ended)

    assert ended.is_set()


# Spec: the design note's attack A3 and the held stack's threat model (27 Dec 2026): the control
# port acts only on a line that names its own job, so no stray connection ends a stack or is told
# of it; the listener is gone once the hold ends.
@pytest.mark.parametrize("line", ["GET / HTTP/1.1", "someone-else end", JOB, "end", " seed", ""])
def test_the_control_port_acts_only_on_a_line_that_names_its_job(line: str) -> None:
    port = stack.free_port()
    with held.control_requests(held.taken(port), JOB, SEEDED) as ended:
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
    spec = job.held_spec("rg-texts", sources, 18080, 18081, minutes=30)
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
# take: the asked hold's end, then the cancel after it, then the results' copy (Sol r1 S3: `down`
# gave up at 300 s while the teardown could still be waiting). A session has ended once it lets the
# run go.
def test_down_waits_through_the_longest_teardown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = run_folder.Run(tmp_path)
    run.update(phase="stopping")
    longest = session.END_SECONDS + session.DOWN_SECONDS + session.RESULTS_SECONDS
    clock = [0.0]

    def sleep(seconds: float) -> None:
        clock[0] += seconds
        if clock[0] >= longest:
            run.update(phase="down", job_state="cancelled")
            supervisor.close()

    monkeypatch.setattr(session, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=sleep))
    supervisor = session.try_lock(run.folder / "supervisor.lock")

    # Spec: P9b: unrelated stdlib sleepers cannot advance this teardown's clock.
    time.sleep(0.001)
    assert clock[0] == 0

    assert session.down("fleet", run) == 0


# Spec: the held stack as one step (27 Dec 2026): the session learns only on the control port that
# the stack serves. So the step takes the port as it begins, where one another program has fails it
# before it seeds, and refuses every connection there until it serves.
def test_a_taken_control_port_fails_the_step_and_a_free_one_is_silent_until_it_serves() -> None:
    with (
        socket.create_server(("127.0.0.1", 0)) as other,
        pytest.raises(sandbox_runner.SandboxError, match="is taken"),
    ):
        held.taken(int(other.getsockname()[1]))

    port = stack.free_port()
    with held.taken(port) as control:
        assert session.seed_answered(started_with(port)) is None
        with held.control_requests(control, JOB, SEEDED):
            assert session.seed_answered(started_with(port)) == SEEDED


# Spec: the same threat model: an answer that is not the job's own in its one form, as another
# program's on that port, is no answer; the session neither takes it for the stack nor fails on it.
@pytest.mark.parametrize(
    "answer",
    [
        b"",
        b"HTTP/1.1 400 Bad Request\r\n",
        b"\xff\xfe\n",
        b"[]\n",
        b'{"job": "another", "seed": {}}\n',
        f'{{"job": "{JOB}", "seed": 1}}\n'.encode(),
    ],
)
def test_another_programs_answer_is_no_answer(
    monkeypatch: pytest.MonkeyPatch, answer: bytes
) -> None:
    monkeypatch.setattr(session, "asked", lambda *_: answer)

    assert session.seed_answered(started_with(1)) is None
