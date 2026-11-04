"""A held stack's end (scripts/sandbox_runner/session.py `ended`, held.py `end_requests`): `down`
asks the hold step to end itself, so its outputs, its server log among them, land through the
fleet's fetch after a step. A cancelled step's outputs are released unfetched (fleet steps.rs,
tick.rs), which lost the hold's server log of b88's trial 2. A step that can't be asked, or doesn't
end in time, is cancelled as before."""

from __future__ import annotations

import importlib
import socket
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

held: ModuleType = importlib.import_module("sandbox_runner.held")
session: ModuleType = importlib.import_module("sandbox_runner.session")
stack: ModuleType = importlib.import_module("sandbox_runner.stack")
common: ModuleType = importlib.import_module("gate_runner.common")

JOB: Final = "dmw-sandbox-held-aaaaaaaa-0001"


class FakeService:
    """A forward as the session holds it: running until stopped."""

    def __init__(self) -> None:
        self.stopped = False

    def running(self) -> bool:
        return not self.stopped

    def stop(self) -> None:
        self.stopped = True


def started_with(port: int) -> object:
    return session.Started(
        origin="http://127.0.0.1:1",
        job_id=JOB,
        forward=FakeService(),
        control=FakeService(),
        control_port=port,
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
    run = session.Run(tmp_path)
    port = stack.free_port()
    with held.end_requests(port, JOB) as ended:

        def wait(_cli: str, job_id: str, _deadline: float) -> dict[str, str]:
            assert job_id == JOB
            if not ended.is_set():
                message = "still holding"
                raise common.GateError(message)
            return {"state": "done"}

        calls = fleet_calls(monkeypatch, wait)
        started = started_with(port)
        session.ended("fleet", run, started)

    assert ended.is_set()
    assert ["fleet", "cancel", JOB] not in calls
    assert calls[-1][:3] == ["fleet", "results", JOB]
    assert run.state()["job_state"] == "done"
    assert started.control.stopped


# Spec: the same brief; the job never outlives the session's teardown. A hold step that doesn't
# answer (its control forward or listener gone) is cancelled, then its results fetched, as before.
def test_a_hold_step_that_does_not_answer_is_cancelled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = session.Run(tmp_path)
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
    run = session.Run(tmp_path)
    port = stack.free_port()
    answers = iter([common.GateError("did not end before the deadline"), {"state": "cancelled"}])

    def wait(*_: object) -> dict[str, str]:
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    with held.end_requests(port, JOB):
        calls = fleet_calls(monkeypatch, wait)
        session.ended("fleet", run, started_with(port))

    assert ["fleet", "cancel", JOB] in calls
    assert run.state()["job_state"] == "cancelled"


# Spec: the design note's attack A3: nothing but a request naming the job ends a hold early, and
# the listener is gone once the hold ends.
def test_only_a_request_naming_the_job_ends_the_hold() -> None:
    port = stack.free_port()
    with held.end_requests(port, JOB) as ended:
        with socket.create_connection(("127.0.0.1", port), timeout=5) as stray:
            stray.sendall(b"someone-else\n")
            assert stray.recv(64) == b""
        assert not ended.is_set()
        assert session.asked_to_end(port, JOB)
        assert ended.wait(5)
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", port), timeout=10).close()


# Spec: the design note's attack A2: a control port the host has taken leaves the hold holding;
# `down` then cancels it, as before.
def test_a_taken_control_port_leaves_the_hold_holding() -> None:
    with socket.create_server(("127.0.0.1", 0)) as taken:
        port = int(taken.getsockname()[1])
        with held.end_requests(port, JOB) as ended:
            assert not ended.is_set()
