"""What a fleet gate checks (PI-5): HEAD when it contains origin/v2, else HEAD merged onto it, as a
pull request's merge ref, made without refs; a merge gate refuses a HEAD that lacks origin/v2, on
the fleet and in its local fallback alike. Fictional repositories only; no fleet job."""

from __future__ import annotations

import dataclasses
import importlib
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from tests.setup.gate_support import FICTIONAL_COMMIT
from tests.setup.worktree_support import commit, git

if TYPE_CHECKING:
    from pathlib import Path

    from tests.setup.gate_support import Unit

REFUSALS = {
    "conflict": "notes.txt",
    "stale-merge": "merge origin/v2 first",
    "stale-merge-here": "merge origin/v2 first",
}


# Spec: F2 refuses, before any work, a full gate that would run the tray stage on a Linux host:
# a Linux lane, or this host when it runs Linux (F2 Sol r1 S1). The database-free lane has no
# tray stage, so it goes ahead, as does a full gate without tray changes or on Windows.
@pytest.mark.parametrize(
    ("lane", "tray", "linux_here", "refused"),
    [
        ("linux-full", True, False, True),
        ("linux-full", False, False, False),
        ("linux", True, False, False),
        ("this-pc", True, True, True),
        ("this-pc", True, False, False),
    ],
)
def test_a_linux_host_never_runs_the_tray_stage(
    monkeypatch: pytest.MonkeyPatch, lane: str, *, tray: bool, linux_here: bool, refused: bool
) -> None:
    plan = importlib.import_module("gate_runner.plan")
    here = dataclasses.replace(plan.LANES["this-pc"], linux=linux_here)
    monkeypatch.setitem(plan.LANES, "this-pc", here)
    found = SimpleNamespace(packaged_in_full_gate=False, tray_in_full_gate=tray)
    request = plan.Request(lane=lane)
    if refused:
        with pytest.raises(plan.GateError, match="--on this-pc"):
            plan.unit_for(request, FICTIONAL_COMMIT, found)
    else:
        unit = plan.unit_for(request, FICTIONAL_COMMIT, found)
        assert (plan.Stage.TRAY in unit.stages) == (tray and lane == "this-pc")


# Spec: GR-1 (31 Oct 2026): the submitting checkout plans the stages, and the fleet job runs the
# unit it was given; on a Linux host whose snapshot has no origin/v2 it never plans again, so a
# fleet gate without tray changes is not refused there.
def test_a_fleet_job_runs_the_unit_it_was_given_and_plans_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    fleet = importlib.import_module("gate_runner.fleet")
    plan = importlib.import_module("gate_runner.plan")
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda: {"name": "gta"})
    found = SimpleNamespace(packaged_in_full_gate=False, tray_in_full_gate=False)
    submitted = plan.unit_for(
        plan.Request(lane="linux-full", purpose=plan.Purpose.BUILD), FICTIONAL_COMMIT, found
    )
    spec = fleet.job(submitted, tmp_path)
    (step,) = spec["steps"]
    on_the_worker = step[step.index("scripts/gate.py") + 1 :]
    monkeypatch.setattr(
        cli.levels, "classified", lambda: pytest.fail("a fleet job's gate plans nothing")
    )
    for name, value in {**spec["env"], "FLEET_OUT": str(tmp_path)}.items():
        monkeypatch.setenv(name, value)
    ran: list[Unit] = []

    def local_gate(unit: Unit, **_kwargs: object) -> int:
        ran.append(unit)
        return 0

    monkeypatch.setattr(cli, "local_gate", local_gate)

    assert cli.main(on_the_worker) == 0
    assert ran == [dataclasses.replace(submitted, workers=spec["requires"]["cores"])]
    assert plan.Stage.TRAY not in submitted.stages


# Spec: PI-5 gates the merge tree without refs; a HEAD containing origin/v2 is gated as it is;
# a conflict refuses; a stale --purpose merge HEAD refuses before submission, and also without a
# fleet CLI, before the local fallback (PI-4/5 Sol r3 R3-1).
@pytest.mark.parametrize("state", ["behind", "contains", *REFUSALS])
def test_a_fleet_gate_checks_head_merged_onto_integration(
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    state: str,
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    fleet = importlib.import_module("gate_runner.fleet")
    base = git(shared, "rev-parse", "HEAD").strip()
    commit(shared, "notes.txt", "integration fix\n")
    integration = git(shared, "rev-parse", "HEAD").strip()
    git(shared, "update-ref", "refs/remotes/origin/v2", integration)
    git(shared, "checkout", "-q", "-b", "builder", integration if state == "contains" else base)
    commit(shared, "notes.txt" if state == "conflict" else "builder.txt", "builder change\n")
    tip, refs = git(shared, "rev-parse", "HEAD").strip(), git(shared, "show-ref")
    monkeypatch.setattr(cli, "ROOT", shared)
    monkeypatch.setattr(cli, "head", lambda **_: tip)
    # No tray change: on a Linux host the tray refusal would come first (F2).
    no_stage = SimpleNamespace(packaged_in_full_gate=False, tray_in_full_gate=False)
    monkeypatch.setattr(cli.levels, "classified", lambda: no_stage)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: None if state.endswith("here") else "fleet")
    inputs: list[str] = []

    def job(unit: SimpleNamespace, _checkout: Path) -> dict[str, object]:
        inputs.append(unit.revision)
        return {}

    def local_gate(_unit: object, **_kwargs: object) -> int:
        inputs.append("the local fallback")
        return 0

    monkeypatch.setattr(fleet, "job", job)
    monkeypatch.setattr(cli, "local_gate", local_gate)
    merge = ["--purpose", "merge", "--decides", "a fictional batch"]
    argv = ["--dry-run", *(merge if state.startswith("stale") else ["--purpose", "build"])]

    if state in REFUSALS:
        assert cli.main(argv) == 1
        assert REFUSALS[state] in capsys.readouterr().err
        assert inputs == []
    else:
        assert cli.main(argv) == 0
        (gated,) = inputs
        if state == "contains":
            assert gated == tip
        else:
            assert git(shared, "show", "-s", "--format=%P", gated).split() == [tip, integration]
            merged_tree = git(shared, "merge-tree", "--write-tree", "origin/v2", tip).strip()
            assert git(shared, "rev-parse", f"{gated}^{{tree}}").strip() == merged_tree
            assert git(shared, "show", f"{gated}:notes.txt") == "integration fix\n"
    assert git(shared, "rev-parse", "HEAD").strip() == tip
    assert git(shared, "show-ref") == refs


# Spec: PI-4/5 Sol r4 R4-1: a merge gate checks HEAD as it is, also when origin/v2 moves after its
# preflight passed (a fetch in between): it never swaps in a merge commit.
def test_a_merge_gate_checks_head_even_when_integration_moves_after_its_preflight(
    shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    fleet = importlib.import_module("gate_runner.fleet")
    tip = git(shared, "rev-parse", "HEAD").strip()
    moved = git(shared, "commit-tree", f"{tip}^{{tree}}", "-p", tip, "-m", "fetched").strip()
    preflight = cli.requested
    inputs: list[str] = []

    def preflight_then_fetch(arguments: object) -> object:
        request = preflight(arguments)
        git(shared, "update-ref", "refs/remotes/origin/v2", moved)
        return request

    def job(unit: SimpleNamespace, _checkout: Path) -> dict[str, object]:
        inputs.append(unit.revision)
        return {}

    monkeypatch.setattr(cli, "ROOT", shared)
    monkeypatch.setattr(cli, "head", lambda **_: tip)
    no_stage = SimpleNamespace(packaged_in_full_gate=False, tray_in_full_gate=False)
    monkeypatch.setattr(cli.levels, "classified", lambda: no_stage)
    monkeypatch.setattr(cli, "requested", preflight_then_fetch)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setattr(fleet, "job", job)

    assert cli.main(["--dry-run", "--purpose", "merge", "--decides", "a fictional batch"]) == 0
    assert inputs == [tip]
