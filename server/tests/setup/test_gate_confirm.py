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
from tests.setup.gate_support import FICTIONAL_COMMIT, Unit, gate_unit

if TYPE_CHECKING:
    import subprocess
    from types import ModuleType

SETS = importlib.import_module("gate_runner.fleet_set")
CONFIRM = importlib.import_module("gate_runner.confirm")
COMMON = importlib.import_module("gate_runner.common")

FAILED_JOB = f"dmw-gate-exchange-{FICTIONAL_COMMIT[:8]}-1a2b3c4d"
RESULT = f"{FAILED_JOB}#5e6f"
DECLARED_SPEC = 9  # the only spec in which the fleet reads declared containers


class FailedLaneFleet:
    """The fleet CLI holding one failed lane on host-a: `status`, `results` and `check` answer as
    the fleet does; `check` says which hosts could take the job, or refuses it, as the fleet
    refuses declared containers in any spec but 9 (its answer to `fleet check`, 19 Dec 2026)."""

    def __init__(
        self,
        *,
        state: str = "failed",
        refused: str | None = None,
        result: str = RESULT,
        later: tuple[str, ...] = ("host-b",),
    ) -> None:
        self.state, self.refused, self.result, self.later = state, refused, result, later
        self.checked: list[dict[str, object]] = []

    def __call__(self, argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        verb = argv[1]
        if verb == "status":
            return completed(0, compact_json_text({"state": self.state, "host": "host-a"}))
        if verb == "results":
            result = {"result": {"id": self.result, "state": self.state}}
            return completed(0, compact_json_text(result))
        if verb == "check":
            job = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
            self.checked.append(job)
            if job.get("containers") and job.get("spec") != DECLARED_SPEC:
                self.refused = f"declared containers need spec = {DECLARED_SPEC}, not {job['spec']}"
            hosts = [
                {"host": "host-a", "verdict": "now"},
                *({"host": host, "verdict": "later"} for host in self.later),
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
    fleet: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    fake: FailedLaneFleet,
    *named: str,
    lane: Unit | None = None,
) -> str:
    """The set file of a static lane and `lane` (an exchange lane), confirming `named`."""
    monkeypatch.setattr(fleet, "capture", fake)
    units = [gate_unit("static", stages=["static-checks"]), lane or gate_unit("exchange")]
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
# and passes on the fleet's own refusal.
def test_a_confirming_run_the_fleet_would_refuse_is_refused_before_anything_is_queued(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FailedLaneFleet(refused="no host has the capability docker")

    with pytest.raises(owned.FleetError, match="no host has the capability docker"):
        confirmed(owned, monkeypatch, fake, FAILED_JOB)
    (probe,) = fake.checked
    assert probe["repair"] == f"confirming {RESULT} on another host than host-a"


# Spec: gate-tool-1219 item 4: `just gate --tests tests/api --confirm JOB` was refused on 19 Dec
# 2026 ("declared containers need spec = 9, the spec of their watched steps, not 12"), so no lane
# that declares its MongoDB could be confirmed. The confirming job, and the probe that asks the
# fleet for its hosts, declare no containers and ask spec 12; the lane's plain job still declares.
# Undeclared, its containers still run beside the step, so it asks the same memory (the review).
def test_a_lane_that_declares_its_containers_can_be_confirmed(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    focused = gate_unit("focused", tests=("tests/api",))
    failed_job = f"dmw-gate-focused-{FICTIONAL_COMMIT[:8]}-1a2b3c4d"
    fake = FailedLaneFleet(result=f"{failed_job}#5e6f")

    payload = json.loads(confirmed(owned, monkeypatch, fake, failed_job, lane=focused))

    plain = owned.job(focused, CHECKOUT)
    assert (plain["kind"], plain["spec"]) == (owned.DECLARED_KIND, DECLARED_SPEC)
    (probe,) = fake.checked
    _, confirming = payload["job"]
    for job in (probe, confirming):
        assert "containers" not in job
        assert job["kind"] != owned.DECLARED_KIND
        assert job["spec"] >= CONFIRM.REPAIR_SPEC
        requires = job["requires"]
        assert isinstance(requires, dict)
        assert requires["ram_gb"] == plain["requires"]["ram_gb"]
    assert confirming["requires"]["hosts"] == ["host-b", "host-d"]


# Spec: the same confirmation asked again re-attaches to the set it made: the hosts the fleet
# names for it today are not part of the set's identity (gate-tool-1219's review: one host fewer
# changed its suffix); a confirmation is still another question than the plain gate.
def test_the_same_confirmation_names_the_same_set_whatever_hosts_the_fleet_names(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = json.loads(confirmed(owned, monkeypatch, FailedLaneFleet(), FAILED_JOB))
    fewer = FailedLaneFleet(later=())
    again = json.loads(confirmed(owned, monkeypatch, fewer, FAILED_JOB))

    assert first["job"][1]["requires"]["hosts"] != again["job"][1]["requires"]["hosts"]
    assert member_ids(first) == member_ids(again)
    assert first["set"]["id"] == again["set"]["id"]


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


# Spec (#303, 20 Dec 2026): a confirming run follows the first run's host rule: a host DMW avoids
# is never named as one that may confirm. When no other host is left, the gate refuses before
# anything is queued and says why: the hosts it avoids, and for a lane that declares its
# containers that the confirming run can't (TR-188, the fleet's), not a list of avoided hosts.
# The fake fleet's other hosts that can take the job are host-b (later) and host-d (now).
@pytest.mark.parametrize(
    ("avoided", "left"),
    [(("host-b",), ("host-d",)), (("host-b", "host-d"), ())],
)
def test_a_confirming_run_never_names_a_host_dmw_avoids(
    owned: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    avoided: tuple[str, ...],
    left: tuple[str, ...],
) -> None:
    words = dict.fromkeys(avoided, "fictional: avoided")
    monkeypatch.setattr(CONFIRM, "AVOIDED_HOSTS", words)
    focused = gate_unit("focused", tests=("tests/api",))
    failed_job = f"dmw-gate-focused-{FICTIONAL_COMMIT[:8]}-1a2b3c4d"
    fake = FailedLaneFleet(result=f"{failed_job}#5e6f")

    if left:
        payload = json.loads(confirmed(owned, monkeypatch, fake, failed_job, lane=focused))
        assert payload["job"][1]["requires"]["hosts"] == list(left)
        return
    with pytest.raises(COMMON.GateError) as refused:
        confirmed(owned, monkeypatch, fake, failed_job, lane=focused)
    assert "DMW avoids on host-b (fictional: avoided)" in str(refused.value)
    assert "TR-188" in str(refused.value)
    assert "nothing was submitted" in str(refused.value)
