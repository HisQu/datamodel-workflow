"""Fleet jobs submitted and waited for together (scripts/gate_runner/fleet.py `JobSet`), the one
DMW fleet client the gate's lanes and `just sandbox` share: in order, each waited for as `wait`
waits, results copied, and what is still open cancelled once the set can't pass (S8 slice 2,
31 Oct 2026), and what each job declares to the fleet. The fleet itself is faked; no job is
submitted."""

from __future__ import annotations

import json
import subprocess
import threading
from concurrent.futures import wait as wait_for_futures
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.setup.fleet_support import check_answer

if TYPE_CHECKING:
    from concurrent.futures import Future
    from types import ModuleType


def answered(code: int = 0, stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(["fleet"], code, "", stderr)


class FakeFleet:
    """`fleet submit`, `wait`, `cancel` and `results` for a set, recording what was asked. A job
    in `until_cancelled` ends only once it is cancelled, as a running job does; one whose cancel
    the fleet refuses (`cancel_refused`) runs on to its end, done."""

    def __init__(self, fleet: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        self.submitted: list[str] = []
        self.cancelled: list[str] = []
        self.copied: list[str] = []
        self.refuse: str | None = None
        self.unreachable_from: int | None = None
        self.interrupt_submitting: str | None = None
        self.interrupt_at: str | None = None
        self.wait_fails_at: str | None = None
        self.wait_fails_once_cancelled: str | None = None
        self.states: dict[str, str] = {}
        self.until_cancelled: set[str] = set()
        self.cancel_refused: set[str] = set()
        self.ends_late: set[str] = set()  # still running when the others' ends are read
        self.refused: list[str] = []
        self._ends = {job_id: threading.Event() for job_id in ("static", "server", "packaged")}
        monkeypatch.setattr(fleet, "submit", self.submit)
        monkeypatch.setattr(fleet, "wait", self.wait)
        monkeypatch.setattr(fleet, "capture", self.capture)
        self.error = fleet.FleetError

    def submit(self, _cli: str, spec: dict[str, object]) -> str | None:
        if self.unreachable_from is not None and len(self.submitted) >= self.unreachable_from:
            return None
        if spec["id"] == self.interrupt_submitting:
            raise KeyboardInterrupt
        if spec["id"] == self.refuse:
            message = f"the fleet refused the gate job: {spec['id']}"
            raise self.error(message)
        self.submitted.append(str(spec["id"]))
        return str(spec["id"])

    def wait(self, _cli: str, job_id: str, _deadline: float) -> dict[str, str]:
        if job_id == self.interrupt_at:
            raise KeyboardInterrupt
        if job_id == self.wait_fails_once_cancelled:
            assert self._ends[job_id].wait(5), f"{job_id} was never cancelled"
        if job_id in {self.wait_fails_at, self.wait_fails_once_cancelled}:
            message = f"fleet job {job_id} did not end before the deadline."
            raise self.error(message)
        if job_id in self.until_cancelled:
            assert self._ends[job_id].wait(5), f"{job_id} was never cancelled"
            if job_id in self.cancel_refused:
                return {"id": job_id, "state": "done", "note": "", "results": f"R/{job_id}"}
            return {"id": job_id, "state": "cancelled", "note": "", "results": ""}
        if job_id in self.ends_late and self._ends[job_id].wait(0.3):
            return {"id": job_id, "state": "cancelled", "note": "", "results": ""}
        state = self.states.get(job_id, "done")
        return {"id": job_id, "state": state, "note": "", "results": f"R/{job_id}"}

    def capture(self, argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        verb, job_id = argv[1], argv[2]
        if verb == "cancel" and job_id in self.cancel_refused:
            self.refused.append(job_id)
            self._ends[job_id].set()  # not cancelled: it runs on to its end
            return answered(4, "the coordinator is not answering")
        if verb == "cancel":
            self.cancelled.append(job_id)
            self._ends[job_id].set()
        else:
            self.copied.append(job_id)
        return answered()


def specs(*ids: str) -> list[dict[str, object]]:
    return [{"id": job_id} for job_id in ids]


def test_a_sets_jobs_are_submitted_in_order_and_each_ones_end_comes_back(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    jobs = fleet.JobSet("fleet")

    assert jobs.submit(specs("static", "server", "packaged")) == ["static", "server", "packaged"]
    ended = jobs.wait_all(fleet.time.monotonic() + 60)

    assert fake.submitted == ["static", "server", "packaged"]
    assert {job_id: answer["state"] for job_id, answer in ended.items()} == dict.fromkeys(
        ("static", "server", "packaged"), "done"
    )
    assert jobs.results(tmp_path) == {job_id: tmp_path / job_id for job_id in fake.submitted}
    assert fake.cancelled == []


def test_a_refusal_after_some_were_queued_cancels_them(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.refuse = "packaged"
    jobs = fleet.JobSet("fleet")

    with pytest.raises(fleet.FleetError, match="refused"):
        jobs.submit(specs("static", "server", "packaged"))

    assert fake.cancelled == ["static", "server"]


# Spec: Sol r1 on slice 2 (31 Oct 2026): an interrupt while the set is being submitted cancels
# the jobs already queued; none runs on unwatched.
def test_an_interrupt_during_submission_cancels_those_queued(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.interrupt_submitting = "packaged"
    jobs = fleet.JobSet("fleet")

    with pytest.raises(KeyboardInterrupt):
        jobs.submit(specs("static", "server", "packaged"))

    assert fake.cancelled == ["static", "server"]


@pytest.mark.parametrize(("unreachable_from", "queued"), [(0, None), (1, "raises")])
def test_an_unreachable_coordinator_is_told_apart_before_and_after_the_first_job(
    fleet: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    unreachable_from: int,
    queued: str | None,
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.unreachable_from = unreachable_from
    jobs = fleet.JobSet("fleet")

    if queued is None:
        # Nothing was queued: the caller may run the work elsewhere, as the gate does here.
        assert jobs.submit(specs("static", "server")) is None
    else:
        with pytest.raises(fleet.FleetError, match="went away after 1 jobs"):
            jobs.submit(specs("static", "server"))
    assert fake.cancelled == ([] if queued is None else ["static"])


# Spec: the signed-off shape (S8, 31 Oct 2026) and Sol r1 on slice 2: once a job ends other than
# done the set can't pass, so the jobs still running are cancelled at once, each once, and their
# ends come back as cancelled.
def test_a_job_that_ends_other_than_done_cancels_the_rest(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.states = {"static": "failed"}
    fake.until_cancelled = {"server", "packaged"}
    jobs = fleet.JobSet("fleet")
    jobs.submit(specs("static", "server", "packaged"))

    ended = jobs.wait_all(fleet.time.monotonic() + 60)

    assert {job_id: answer["state"] for job_id, answer in ended.items()} == {
        "static": "failed",
        "server": "cancelled",
        "packaged": "cancelled",
    }
    assert sorted(fake.cancelled) == ["packaged", "server"]


# Spec: Sol r1 on slice 2: a wait that fails (its deadline passed) ends the set; every job still
# open is cancelled, and the error names them.
def test_a_wait_that_fails_cancels_the_open_jobs_and_names_them(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.wait_fails_at = "server"
    fake.until_cancelled = {"static"}
    jobs = fleet.JobSet("fleet")
    jobs.submit(specs("static", "server"))

    with pytest.raises(fleet.FleetError, match=r"The set's jobs cancelled: static, server\.$"):
        jobs.wait_all(fleet.time.monotonic() + 60)

    assert fake.cancelled == ["static", "server"]


# Spec: Sol r2 on slice 2: a job whose wait had already answered when another's failed end was
# read has ended; it is not cancelled. Both waits answer before the set reads either, the failed
# one read first.
def test_a_job_that_had_ended_when_another_failed_is_not_cancelled(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.states = {"static": "failed"}

    def both_answered_failed_first(futures: dict[Future[object], str]) -> list[Future[object]]:
        wait_for_futures(futures)
        return list(futures)  # in submission order: static's failed end first

    monkeypatch.setattr(fleet, "as_completed", both_answered_failed_first)
    jobs = fleet.JobSet("fleet")
    jobs.submit(specs("static", "server"))

    ended = jobs.wait_all(fleet.time.monotonic() + 60)

    assert {job_id: answer["state"] for job_id, answer in ended.items()} == {
        "static": "failed",
        "server": "done",
    }
    assert fake.cancelled == []


# Spec: Sol r2 on slice 2: a wait that fails after a failed lane cancelled the rest names every
# job the set cancelled, not only those cancelled at that moment.
def test_a_wait_that_fails_after_a_cancellation_names_every_job_cancelled(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.states = {"static": "failed"}
    fake.wait_fails_once_cancelled = "server"
    jobs = fleet.JobSet("fleet")
    jobs.submit(specs("static", "server"))

    with pytest.raises(fleet.FleetError, match=r"The set's jobs cancelled: server\.$"):
        jobs.wait_all(fleet.time.monotonic() + 60)

    assert fake.cancelled == ["server"]


# Spec: Sol r3 on slice 2: a cancel the fleet doesn't confirm (the coordinator gone) is not taken
# for one. The job stays open, is said aloud with the command to repeat, and the set reads its end.
def test_a_cancel_the_fleet_refuses_leaves_the_job_open_and_said(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.states = {"static": "failed"}
    fake.until_cancelled = fake.cancel_refused = {"server"}
    jobs = fleet.JobSet("fleet")
    jobs.submit(specs("static", "server"))

    ended = jobs.wait_all(fleet.time.monotonic() + 60)

    assert fake.refused == ["server"]
    assert jobs.cancelled == []
    assert ended["server"]["state"] == "done"
    assert (
        "`fleet cancel server` failed (the coordinator is not answering)" in capsys.readouterr().err
    )


# Spec: Sol r3 on slice 2: when a wait fails, the error names the jobs cancelled and, apart, those
# whose cancel the fleet didn't confirm, which may still run.
def test_a_wait_that_fails_names_the_jobs_not_confirmed_cancelled(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.wait_fails_at = "server"
    fake.until_cancelled = fake.cancel_refused = {"static"}
    jobs = fleet.JobSet("fleet")
    jobs.submit(specs("static", "server"))

    with pytest.raises(
        fleet.FleetError,
        match=r"cancelled: server\. Not confirmed cancelled, so they may still run: static\.$",
    ):
        jobs.wait_all(fleet.time.monotonic() + 60)

    assert (fake.refused, fake.cancelled) == (["static"], ["server"])


# Spec: the orchestrator, 31 Oct 2026 (PK-4+5: a focused failure cancelled the static and
# server lanes, so the next round reran all three): without cancel_on_failure, as a builder's
# gate waits, a failed job leaves the others running to their own ends.
def test_without_cancel_on_failure_the_other_jobs_run_to_their_ends(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.states = {"static": "failed"}
    fake.ends_late = {"server"}
    jobs = fleet.JobSet("fleet", cancel_on_failure=False)
    jobs.submit(specs("static", "server"))

    ended = jobs.wait_all(fleet.time.monotonic() + 60)

    assert {job_id: answer["state"] for job_id, answer in ended.items()} == {
        "static": "failed",
        "server": "done",
    }
    assert fake.cancelled == []


def test_an_interrupt_while_waiting_cancels_the_jobs_still_open(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.interrupt_at = "server"
    jobs = fleet.JobSet("fleet")
    jobs.submit(specs("static", "server", "packaged"))

    with pytest.raises(KeyboardInterrupt):
        jobs.wait_all(fleet.time.monotonic() + 60)

    # A job that ended is never cancelled; every other one is, once.
    assert set(fake.cancelled) == set(fake.submitted) - set(jobs.ended)
    assert "server" in fake.cancelled
    assert len(fake.cancelled) == len(set(fake.cancelled))


def test_a_fleet_error_is_a_gate_error_so_the_gates_own_handling_stays(fleet: ModuleType) -> None:
    assert issubclass(fleet.FleetError, fleet.GateError)


# Spec: the orchestrator's brief (1 Nov 2026) on fleet's F99 result contract (fleet-jobs skill):
# an undeclared job still tells its owner's webhook of its end. Every job DMW submits, the gate's
# lanes, the sandbox's and the rehearsal's, goes through `submit` and is waited on or read back by
# whoever submitted it, so the job the fleet reads declares notify = false.
def test_every_job_dmw_submits_declares_that_no_webhook_is_told_of_its_end(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    read: list[dict[str, object]] = []

    def fleet_submit(argv: list[str], **_options: object) -> subprocess.CompletedProcess[str]:
        if argv[1] == "check":  # the check before each submit (test_fleet_avoided_hosts.py)
            return check_answer(argv)
        read.append(json.loads(Path(argv[2]).read_text(encoding="utf-8")))
        return subprocess.CompletedProcess(argv, 0, '{"submitted": ["dmw-gate-1"]}', "")

    monkeypatch.setattr(fleet, "capture", fleet_submit)

    assert fleet.submit("fleet", {"id": "dmw-gate-1"}) == "dmw-gate-1"
    assert read == [{"id": "dmw-gate-1", "notify": False}]
