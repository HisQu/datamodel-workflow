"""A gate's unit and lane as the fleet job that runs them (scripts/gate_runner/plan.py,
fleet.py): one kind for each set of needs, the unit in the job's environment and nothing as
option text, an ask that covers the lane's containers, and a unit that doesn't read failing the
job closed (S8 slice 1, 31 Oct 2026)."""

from __future__ import annotations

import dataclasses
import importlib
import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.gate_support import FICTIONAL_COMMIT, gate_unit

if TYPE_CHECKING:
    from types import ModuleType

# The fleet's owner set DMW's band: at or below 550, after OWL-RS's work (26 Oct 2026).
DMW_PRIORITY_CEILING: Final = 550


# Spec: S8 slice 1 (31 Oct 2026): a lane's needs pick one kind each (the fleet owner: one kind per
# need set, merge purpose on the job, F64); until F64 folds them, merge gates of the full and
# local kinds take their twins. The job's requested priority stays 540 (the fleet owns effective
# priority); the unit travels in the job's environment, its worker count filled from the ask.
@pytest.mark.parametrize(
    ("lane", "purpose", "kind"),
    [
        ("this-pc", "build", "dmw.gate-local"),
        ("this-pc", "merge", "dmw.gate-local-merge"),
        ("linux-full", "build", "dmw.gate-full"),
        ("linux-full", "merge", "dmw.gate-full-merge"),
        ("linux", None, "dmw.gate"),
        ("docker-pytest", None, "dmw.gate-docker"),
    ],
)
def test_each_lane_is_a_dmw_job_that_runs_its_unit_at_the_gated_commit(
    fleet: ModuleType, lane: str, purpose: str | None, kind: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FLEET_OWNER", "t3:sample-thread")
    gta: dict[str, object] = {"name": "gta", "source": {"git": "C:/mirror", "rev": "a" * 40}}
    pinned_at: list[str] = []

    def fleet_input(revision: str) -> dict[str, object]:
        pinned_at.append(revision)
        return gta

    monkeypatch.setattr(fleet.gta_input, "fleet_input", fleet_input)
    decides = "batch C at e8fc21ae7" if purpose == "merge" else None
    stages = None if lane != "this-pc" else ["static-checks", "server-tests", "check-visible-ids"]
    tests = ("tests/api/a.py",) if lane == "docker-pytest" else ()
    unit = gate_unit(lane, stages, tests=tests, purpose=purpose, decides=decides)
    spec = fleet.job(unit, Path("C:/checkout"))
    (step,) = spec["steps"]

    assert spec["kind"] == kind
    assert (spec["group"], spec["owner"]) == ("dmw", "t3:sample-thread")
    assert spec["priority"] <= DMW_PRIORITY_CEILING
    assert spec["priority"] == 540
    assert spec["priority_reason"] == (decides if purpose == "merge" else fleet.PRIORITY_REASON)
    assert spec.get("priority_class") == ("merge-gate" if purpose == "merge" else None)
    # The job runs in its first git input; a host that can't read GTA gets the pinned one too.
    ships_gta = fleet.LANES[lane].ships_gta
    checkout = {"name": "checkout", "source": {"git": "C:/checkout", "rev": FICTIONAL_COMMIT}}
    assert spec["inputs"] == ([checkout, gta] if ships_gta else [checkout])
    # Sol r1: the pinned GTA is the gated commit's, not this checkout's.
    assert pinned_at == ([FICTIONAL_COMMIT] if ships_gta else [])
    assert spec["id"].startswith(f"dmw-gate-{lane}-{FICTIONAL_COMMIT[:8]}-")
    # No option travels as text: the step names the gate, the unit is in the environment.
    assert step[step.index("scripts/gate.py") :] == ["scripts/gate.py", "--fleet-job"]
    sent = importlib.import_module("gate_runner.plan").GateUnit.from_json(
        spec["env"][fleet.UNIT_VARIABLE]
    )
    cores = spec["requires"]["cores"]
    filled = gate_unit(lane, stages, tests=tests, purpose=purpose, decides=decides, workers=cores)
    assert sent == filled
    # The kind owns roles and hosts; a job only adds to them and names no host.
    assert "roles" not in spec["requires"]
    assert "hosts" not in spec["requires"]
    assert "prefer" not in spec


def test_the_linux_lanes_load_the_fleet_toolchain_and_the_full_one_needs_docker_and_chromium(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda _revision: {})
    whole = ["static-checks", "server-tests", "check-visible-ids"]
    full = fleet.job(gate_unit("linux-full", whole, purpose="build"), Path("/c"))
    static = fleet.job(gate_unit("linux", workers=3), Path("/c"))

    for spec in (full, static):
        assert spec["steps"][0][:2] == ["sh", "-c"]
        assert "install-toolchain.sh env" in spec["steps"][0][2]
        assert spec["requires"]["os"] == "linux"
    # Spec: every full gate runs the browser check, so it needs the host's chromium-deps.
    assert full["requires"] == {
        "os": "linux",
        "has": ["chromium-deps", "docker"],
        "cores": 8,
        "ram_gb": 11,
    }
    assert (full["est_min"], full["stall_after_min"]) == (15, 30)
    assert "has" not in static["requires"]
    assert (
        importlib.import_module("gate_runner.plan")
        .GateUnit.from_json(static["env"][fleet.UNIT_VARIABLE])
        .workers
        == 3
    )


# Spec: the fleet owner, 31 Oct 2026: focused MongoDB tests go to dmw.gate-docker on the focused
# profile, about 3 GB from the proof's 1.2 GB peak; no exchange stack.
def test_focused_pytest_is_a_docker_job_for_the_named_tests_without_the_exchange_stack(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda _revision: {})
    plan = importlib.import_module("gate_runner.plan")
    request = plan.Request(lane="docker-pytest", tests=("tests/api/a.py",))
    unit = plan.unit_for(request, FICTIONAL_COMMIT, None)
    spec = fleet.job(unit, Path("/c"))

    assert spec["kind"] == "dmw.gate-docker"
    assert spec["requires"] == {"os": "linux", "has": ["docker"], "cores": 2, "ram_gb": 3}
    assert unit.stages == {plan.Stage.SERVER_TESTS}
    assert unit.tests == ("tests/api/a.py",)
    assert plan.LANES[unit.lane].profile == "focused"


# Spec: the fleet owner, 31 Oct 2026: on dmw.gate-docker every container's --memory and --cpus
# fit within the job's ask, the containers together too; every lane of that kind is held to it.
def test_each_docker_lanes_containers_fit_within_its_ask(fleet: ModuleType) -> None:
    mongo_search = importlib.import_module("mongo_search")
    docker_lanes = {
        name: lane
        for name, lane in fleet.LANES.items()
        if fleet.KINDS[lane.needs] == "dmw.gate-docker"
    }
    assert docker_lanes  # the focused lane, at least
    for name, lane in docker_lanes.items():
        profile = mongo_search.PROFILES[lane.profile]
        memories = (profile.mongod_memory, profile.mongot_memory)
        assert all(memory.endswith("g") for memory in memories), name
        gibibytes = sum(float(memory.removesuffix("g")) for memory in memories)
        assert gibibytes * 2**30 <= lane.ask.ram_gb * 10**9, name
        assert 2 * float(profile.cpus) <= lane.ask.cores, name


# Spec: GR-1: a fleet job runs only the unit it was given; a unit that doesn't read, names
# another format or a short commit, or a stage its lane can't run, fails the job closed.
@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"format": "dmw-gate-unit/0"}, "doesn't read"),
        ({"revision": "0123abc"}, "full commit"),
        ({"stages": ["check-tray"], "lane": "linux-full"}, "can't run"),
        ({"stages": ["a-stage-nobody-knows"]}, "doesn't read"),
        ({"workers": 0}, "doesn't read"),
    ],
)
def test_a_unit_that_does_not_read_fails_the_job_closed(
    change: dict[str, object], error: str
) -> None:
    plan = importlib.import_module("gate_runner.plan")
    unit = gate_unit("linux-full", ["static-checks", "server-tests"], workers=2)
    assert plan.GateUnit.from_json(unit.to_json()) == unit
    text = json.dumps({**json.loads(unit.to_json()), **change})  # noqa: TID251 - the unit's wire form

    with pytest.raises(plan.GateError, match=error):
        plan.GateUnit.from_json(text)


# Spec: Sol r1 on slice 1 (31 Oct 2026): every lane, with its packaged stage or without, on this
# PC's platform or the other, needs a set of capabilities one fleet kind takes; this PC's lane
# is placed by its local stack, so it never asks for privileged Docker.
@pytest.mark.parametrize("linux_here", [True, False])
def test_every_lanes_needs_have_a_kind(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, *, linux_here: bool
) -> None:
    plan = importlib.import_module("gate_runner.plan")
    monkeypatch.setitem(
        plan.LANES, "this-pc", dataclasses.replace(plan.LANES["this-pc"], linux=linux_here)
    )
    for name, lane in plan.LANES.items():
        for stages in (lane.stages, lane.stages - {plan.Stage.PACKAGED}):
            assert lane.needs_for(stages) in fleet.KINDS, (name, sorted(stages))
    local = plan.LANES["this-pc"]
    assert plan.Need.DOCKER_PRIVILEGED not in local.needs_for(local.stages)
