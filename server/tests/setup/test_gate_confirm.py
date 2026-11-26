"""`just gate --confirm JOB`: the confirming rerun of a lane that failed on one host, which the
fleet admits as a repair (its F3, job spec 12: `repair` and `[requires] hosts` other than the failed
one; TR-47, TR-187), while every other lane's job stays as it is. Fictional jobs and hosts only."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.json_forms import compact_json_text
from tests.setup.fleet_support import CHECKOUT, bounds, completed, member_ids
from tests.setup.gate_support import FICTIONAL_COMMIT, gate_unit

if TYPE_CHECKING:
    import subprocess
    from types import ModuleType

SETS = importlib.import_module("gate_runner.fleet_set")
CONFIRM = importlib.import_module("gate_runner.confirm")
COMMON = importlib.import_module("gate_runner.common")

FAILED_JOB = f"dmw-gate-exchange-{FICTIONAL_COMMIT[:8]}-1a2b3c4d"
RESULT = f"{FAILED_JOB}#5e6f"


class FailedLaneFleet:
    """The fleet CLI holding one failed lane on host-a: `status`, `results` and `check` answer as
    the fleet does; `check` says which hosts could take the job, or refuses it."""

    def __init__(self, *, state: str = "failed", refused: str | None = None) -> None:
        self.state, self.refused = state, refused
        self.checked: list[dict[str, object]] = []

    def __call__(self, argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        verb = argv[1]
        if verb == "status":
            return completed(0, compact_json_text({"state": self.state, "host": "host-a"}))
        if verb == "results":
            return completed(0, compact_json_text({"result": {"id": RESULT, "state": self.state}}))
        if verb == "check":
            self.checked.append(json.loads(Path(argv[2]).read_text(encoding="utf-8")))
            hosts = [
                {"host": "host-a", "verdict": "now"},
                {"host": "host-b", "verdict": "later"},
                {"host": "host-c", "verdict": "never"},
                {"host": "host-d", "verdict": "now"},
            ]
            answer = {
                "jobs": [{"hosts": hosts}],
                **({"refused": self.refused} if self.refused else {}),
            }
            return completed(1 if self.refused else 0, compact_json_text(answer))
        return completed(2, "")


def confirmed(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, fake: FailedLaneFleet, *named: str
) -> str:
    """The set file of a static and an exchange lane, confirming `named`."""
    monkeypatch.setattr(fleet, "capture", fake)
    units = [gate_unit("static", stages=["static-checks"]), gate_unit("exchange")]
    confirms = CONFIRM.confirmations("fleet", units, named, CHECKOUT, bounds(fleet))
    return str(SETS.set_text(SETS.gate_set(units, CHECKOUT, bounds(fleet), confirms=confirms)))


# Spec: the failed lane's job is the confirming run the fleet's refusal spells (fleet-jobs SKILL.md,
# "After a failure"): spec 12 or later, `repair = "confirming RESULT on …"` naming the result and
# the host it failed on, read from the fleet, and only hosts other than that one which can take
# it. Every other lane's job is the one the gate would submit without --confirm.
def test_the_failed_lane_runs_again_on_another_host_and_the_others_as_they_are(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    payload = json.loads(confirmed(owned, monkeypatch, FailedLaneFleet(), FAILED_JOB))
    plain = SETS.gate_set(
        [gate_unit("static", stages=["static-checks"]), gate_unit("exchange")],
        CHECKOUT,
        bounds(owned),
    )

    static, exchange = payload["job"]
    assert exchange["spec"] >= CONFIRM.REPAIR_SPEC
    assert exchange["repair"] == f"confirming {RESULT} on another host than host-a"
    assert exchange["requires"]["hosts"] == ["host-b", "host-d"]
    assert "host-a" in exchange["pin_reason"]
    unchanged = {key: value for key, value in static.items() if key != "id"}
    assert unchanged == {key: value for key, value in plain["job"][0].items() if key != "id"}
    # A confirmation is another question: another set, whose ids the fleet doesn't know yet.
    assert not set(member_ids(payload)) & set(member_ids(plain))


# Spec: the gate asks the fleet which hosts could take the repaired job (`fleet check`, a dry run)
# and passes on the fleet's own refusal, as for declared containers, which its spec 9 alone reads.
def test_a_confirming_run_the_fleet_would_refuse_is_refused_before_anything_is_queued(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FailedLaneFleet(refused="declared containers need spec = 9, not 12")

    with pytest.raises(owned.FleetError, match="declared containers need spec = 9"):
        confirmed(owned, monkeypatch, fake, FAILED_JOB)
    (probe,) = fake.checked
    assert probe["repair"] == f"confirming {RESULT} on another host than host-a"


# Spec: only a failed lane of this gate is confirmed: a job the fleet holds otherwise, a RUN that is
# not its last result, or a job of another commit or lane is refused, naming why.
@pytest.mark.parametrize(
    ("state", "named", "why"),
    [
        ("done", FAILED_JOB, "not failed"),
        ("failed", f"{FAILED_JOB}#0000", "last result"),
        ("failed", "dmw-gate-exchange-ffffffff-1a2b3c4d", "names no lane of this gate"),
    ],
)
def test_only_a_failed_lane_of_this_gate_is_confirmed(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch, state: str, named: str, why: str
) -> None:
    with pytest.raises(COMMON.GateError, match=why):
        confirmed(owned, monkeypatch, FailedLaneFleet(state=state), named)


# Spec: the fleet reads `repair` from job spec 12; a job that declares a later spec keeps it.
def test_the_repair_raises_the_spec_to_12_and_keeps_a_later_one() -> None:
    failure = CONFIRM.Failure(FAILED_JOB, RESULT, "host-a")

    assert failure.repaired({"spec": 9})["spec"] == CONFIRM.REPAIR_SPEC
    assert failure.repaired({})["spec"] == CONFIRM.REPAIR_SPEC
    assert failure.repaired({"spec": 13})["spec"] == 13
