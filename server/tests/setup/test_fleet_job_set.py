"""Fleet jobs submitted and waited for together (scripts/gate_runner/fleet.py `JobSet`), the one
DMW fleet client the gate's lanes and `just sandbox` share: in order, each waited for as `wait`
waits, results copied, and what is still open cancelled when the set can't finish (S8 slice 2,
31 Oct 2026). The fleet itself is faked; no job is submitted."""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType


def answered(code: int = 0, stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(["fleet"], code, "", stderr)


class FakeFleet:
    """`fleet submit`, `wait`, `cancel` and `results` for a set, recording what was asked."""

    def __init__(self, fleet: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        self.submitted: list[str] = []
        self.cancelled: list[str] = []
        self.copied: list[str] = []
        self.refuse: str | None = None
        self.unreachable_from: int | None = None
        self.interrupt_at: str | None = None
        monkeypatch.setattr(fleet, "submit", self.submit)
        monkeypatch.setattr(fleet, "wait", self.wait)
        monkeypatch.setattr(fleet, "capture", self.capture)
        self.error = fleet.FleetError

    def submit(self, _cli: str, spec: dict[str, object]) -> str | None:
        if self.unreachable_from is not None and len(self.submitted) >= self.unreachable_from:
            return None
        if spec["id"] == self.refuse:
            message = f"the fleet refused the gate job: {spec['id']}"
            raise self.error(message)
        self.submitted.append(str(spec["id"]))
        return str(spec["id"])

    def wait(self, _cli: str, job_id: str, _deadline: float) -> dict[str, str]:
        if job_id == self.interrupt_at:
            raise KeyboardInterrupt
        return {"id": job_id, "state": "done", "note": "", "results": f"R/{job_id}"}

    def capture(self, argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        verb, job_id = argv[1], argv[2]
        (self.cancelled if verb == "cancel" else self.copied).append(job_id)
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


def test_an_interrupt_while_waiting_cancels_the_jobs_still_open(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeFleet(fleet, monkeypatch)
    fake.interrupt_at = "server"
    jobs = fleet.JobSet("fleet")
    jobs.submit(specs("static", "server", "packaged"))

    with pytest.raises(KeyboardInterrupt):
        jobs.wait_all(fleet.time.monotonic() + 60)

    # static ended before the interrupt was read; the rest are cancelled, nothing twice.
    assert "static" not in fake.cancelled
    assert set(fake.cancelled) == {"server", "packaged"} - set(jobs.ended)
    assert len(fake.cancelled) == len(set(fake.cancelled))


def test_a_fleet_error_is_a_gate_error_so_the_gates_own_handling_stays(fleet: ModuleType) -> None:
    assert issubclass(fleet.FleetError, fleet.GateError)
