"""What a fleet gate checks (PI-5): HEAD when it contains origin/v2, else HEAD merged onto it, as a
pull request's merge ref, made without refs; a merge gate refuses a HEAD that lacks origin/v2, on
the fleet and in its local fallback alike. Fictional repositories only; no fleet job."""

from __future__ import annotations

import dataclasses
import importlib
import json
import subprocess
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


@pytest.fixture(autouse=True)
def fictional_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    """A fleet gate's set names its owner, its dry run's too (fleet_set.py)."""
    monkeypatch.setenv("FLEET_OWNER", "t3:fictional-builder")


# Spec: F2 (F2 Sol r1 S1) and S8 slice 2: the tray runs only on Windows. On the fleet its lane
# asks for a Windows host; a gate run here on another platform refuses, before any lane runs, a
# change whose units include the tray, and runs those without it.
@pytest.mark.parametrize(
    ("platform", "tray", "refused"),
    [
        ("linux", True, True),
        ("linux", False, False),
        ("win32", True, False),
    ],
)
def test_a_gate_run_here_runs_the_tray_lane_only_on_windows(
    monkeypatch: pytest.MonkeyPatch, platform: str, *, tray: bool, refused: bool
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    plan = importlib.import_module("gate_runner.plan")
    found = SimpleNamespace(packaged_in_full_gate=False, tray_in_full_gate=tray)
    units = plan.units_for(plan.Request(purpose=plan.Purpose.BUILD), FICTIONAL_COMMIT, found)
    ran: list[str] = []

    def local_gate(unit: Unit, **_kwargs: object) -> int:
        ran.append(unit.lane)
        return 0

    monkeypatch.setattr(cli.sys, "platform", platform)
    monkeypatch.setattr(cli, "local_gate", local_gate)

    if refused:
        with pytest.raises(plan.GateError, match="tray"):
            cli.here(units)
        assert ran == []
    else:
        assert cli.here(units) == 0
        assert ("tray" in ran) is tray


# Spec: GR-1 (31 Oct 2026): the submitting checkout plans the stages, and the fleet job runs the
# unit it was given; on a Linux host whose snapshot has no origin/v2 it never plans again.
def test_a_fleet_job_runs_the_unit_it_was_given_and_plans_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    fleet = importlib.import_module("gate_runner.fleet")
    plan = importlib.import_module("gate_runner.plan")
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda _revision: {"name": "gta"})
    found = SimpleNamespace(packaged_in_full_gate=False, tray_in_full_gate=False)
    units = plan.units_for(plan.Request(purpose=plan.Purpose.BUILD), FICTIONAL_COMMIT, found)
    (submitted,) = (unit for unit in units if unit.label == "server-rest")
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


# Spec: the orchestrator, 31 Oct 2026: QL-3's dmw-gate-docker-pytest-27443d84-7511 and QL-12's
# dmw-gate-linux-c23267e2-72cb, planned by a `just gate` older than the gated commit's, died with
# argparse's exit 2 and no gate summary. Such a job, with options this gate no longer reads or
# with no unit, runs nothing and ends its log with a summary that names the fix.
@pytest.mark.parametrize(
    "argv",
    [
        ["--local", "--fleet-job", "--only-mongo", "--stack-profile", "focused", "--workers", "2"],
        ["--local", "--fleet-job", "--workers", "2"],
    ],
)
def test_a_job_an_older_gate_planned_ends_with_a_summary_naming_the_fix(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, argv: list[str]
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    monkeypatch.setenv("FLEET_OUT", str(tmp_path))
    monkeypatch.delenv(cli.plan.UNIT_VARIABLE, raising=False)
    monkeypatch.setattr(cli, "local_gate", lambda *_a, **_k: pytest.fail("it runs no plan"))

    assert cli.main(argv) == 1

    log = (tmp_path / cli.fleet.LOG_NAME).read_text(encoding="utf-8")
    (summary,) = [line for line in log.splitlines() if line.startswith("GATE FAILED")]
    assert summary.endswith("Merge origin/v2 into the branch and run `just gate` again.")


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
    monkeypatch.setattr(cli.levels, "classified", lambda *_args: no_stage)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: None if state.endswith("here") else "fleet")
    inputs: list[str] = []

    def job(unit: SimpleNamespace, _checkout: Path, **_options: object) -> dict[str, object]:
        inputs.append(unit.revision)
        return {"id": "dmw-gate-fictional"}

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
        # Every lane's job gates the one commit.
        (gated,) = set(inputs)
        if state == "contains":
            assert gated == tip
        else:
            assert git(shared, "show", "-s", "--format=%P", gated).split() == [tip, integration]
            merged_tree = git(shared, "merge-tree", "--write-tree", "origin/v2", tip).strip()
            assert git(shared, "rev-parse", f"{gated}^{{tree}}").strip() == merged_tree
            assert git(shared, "show", f"{gated}:notes.txt") == "integration fix\n"
    assert git(shared, "rev-parse", "HEAD").strip() == tip
    assert git(shared, "show-ref") == refs


# Spec: the orchestrator, 31 Oct 2026, from S4's witness (a branch's older gate submitted a job
# shape origin/v2 had retired): a fleet gate refuses, before any job, naming the merge to do,
# when HEAD lacks origin/v2 and the gate code this checkout runs differs from origin/v2's; once
# HEAD holds origin/v2, or that code is the same, it goes ahead.
@pytest.mark.parametrize(
    ("state", "refused"), [("behind", True), ("contains", False), ("same", False)]
)
def test_a_gate_whose_own_code_is_behind_origin_is_refused_before_any_job(
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    state: str,
    *,
    refused: bool,
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    fleet = importlib.import_module("gate_runner.fleet")
    code = "scripts/gate_runner/fictional_planner.py"
    (shared / code).parent.mkdir(parents=True)
    commit(shared, code, "plans the old way\n")
    base = git(shared, "rev-parse", "HEAD").strip()
    commit(shared, "notes.txt" if state == "same" else code, "plans the new way\n")
    integration = git(shared, "rev-parse", "HEAD").strip()
    git(shared, "update-ref", "refs/remotes/origin/v2", integration)
    git(shared, "checkout", "-q", "-b", "builder", integration if state == "contains" else base)
    commit(shared, "builder.txt", "builder change\n")
    tip = git(shared, "rev-parse", "HEAD").strip()
    inputs: list[str] = []

    def job(unit: SimpleNamespace, _checkout: Path, **_options: object) -> dict[str, object]:
        inputs.append(unit.revision)
        return {"id": "dmw-gate-fictional"}

    monkeypatch.setattr(cli, "ROOT", shared)
    monkeypatch.setattr(cli, "head", lambda **_: tip)
    monkeypatch.setattr(cli, "gate_code", lambda: [code])
    no_stage = SimpleNamespace(packaged_in_full_gate=False, tray_in_full_gate=False)
    monkeypatch.setattr(cli.levels, "classified", lambda *_args: no_stage)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setattr(fleet, "job", job)

    code_returned = cli.main(["--dry-run", "--purpose", "build"])

    if refused:
        assert code_returned == 1
        error = capsys.readouterr().err
        assert "merge origin/v2 first: HEAD lacks it" in error
        assert error.strip().endswith(f"differs from its: {code}")
        assert inputs == []
    else:
        assert code_returned == 0
        assert inputs


def test_the_gate_code_compared_is_what_this_process_loaded_from_scripts() -> None:
    running = importlib.import_module("gate_runner.cli").gate_code()

    planner = {
        "scripts/gate_runner/cli.py",
        "scripts/gate_runner/plan.py",
        "scripts/mongo_search.py",
    }
    assert planner <= set(running)
    assert all(path.startswith("scripts/") for path in running)


# Spec: PI-4/5 Sol r4 R4-1: a merge gate checks HEAD as it is, also when origin/v2 moves after it
# was read (a fetch while the gate plans): it never swaps in a merge commit.
def test_a_merge_gate_checks_head_even_when_integration_moves_after_its_preflight(
    shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    fleet = importlib.import_module("gate_runner.fleet")
    tip = git(shared, "rev-parse", "HEAD").strip()
    moved = git(shared, "commit-tree", f"{tip}^{{tree}}", "-p", tip, "-m", "fetched").strip()
    inputs: list[str] = []
    no_stage = SimpleNamespace(packaged_in_full_gate=False, tray_in_full_gate=False)

    def classified_then_fetch(*_args: object) -> SimpleNamespace:
        git(shared, "update-ref", "refs/remotes/origin/v2", moved)
        return no_stage

    def job(unit: SimpleNamespace, _checkout: Path, **_options: object) -> dict[str, object]:
        inputs.append(unit.revision)
        return {"id": "dmw-gate-fictional"}

    monkeypatch.setattr(cli, "ROOT", shared)
    monkeypatch.setattr(cli, "head", lambda **_: tip)
    monkeypatch.setattr(cli.levels, "classified", classified_then_fetch)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setattr(fleet, "job", job)

    assert cli.main(["--dry-run", "--purpose", "merge", "--decides", "a fictional batch"]) == 0
    assert set(inputs) == {tip}


# Spec: Sol r1 on slice 1 (31 Oct 2026): HEAD and the integration commit are read once, so the
# commit classified is the commit gated, also when HEAD moves while the gate is submitted.
def test_the_commit_classified_is_the_commit_gated(
    shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    fleet = importlib.import_module("gate_runner.fleet")
    first = git(shared, "rev-parse", "HEAD").strip()
    commit(shared, "later.txt", "a commit landing while the gate is submitted\n")
    later = git(shared, "rev-parse", "HEAD").strip()
    heads = iter([first, later, later])
    classified_at: list[str] = []
    gated: list[str] = []

    def classified(_root: Path, tip: str, _integration: str) -> SimpleNamespace:
        classified_at.append(tip)
        return SimpleNamespace(packaged_in_full_gate=False, tray_in_full_gate=False)

    def job(unit: SimpleNamespace, _checkout: Path, **_options: object) -> dict[str, object]:
        gated.append(unit.revision)
        return {"id": "dmw-gate-fictional"}

    monkeypatch.setattr(cli, "ROOT", shared)
    monkeypatch.setattr(cli, "head", lambda **_: next(heads))
    monkeypatch.setattr(cli.levels, "classified", classified)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setattr(fleet, "job", job)

    assert cli.main(["--dry-run", "--purpose", "build"]) == 0
    assert classified_at == [first]
    assert set(gated) == {first}


# Spec: Sol r1 and r2 on slice 1 (31 Oct 2026): the GTA a fleet job is given is the one the
# commit it gates pins, fetched from the repository that pin names, not from this checkout's.
def test_the_pinned_gta_is_read_at_the_gated_commit(
    shared: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    gta_input = importlib.import_module("gate_runner.gta_input")

    def pin(gta_commit: str, repository: str = "HisQu/GTA") -> None:
        requirement = f"gta @ git+ssh://git@example.invalid/{repository}.git@{gta_commit}"
        schema = {
            "$defs": {"GtaConfiguration": {"properties": {"requirement": {"default": requirement}}}}
        }
        (shared / gta_input.SCHEMA_PATH).parent.mkdir(parents=True, exist_ok=True)
        commit(shared, gta_input.SCHEMA_PATH, json.dumps(schema))  # noqa: TID251 - a fictional schema

    pin("a" * 40, "HisQu/GTA-committed")
    gated = git(shared, "rev-parse", "HEAD").strip()
    pin("b" * 40, "HisQu/GTA-later")
    monkeypatch.setattr(gta_input, "ROOT", shared)
    monkeypatch.setattr(gta_input, "MIRROR", tmp_path / "gta.git")
    fetched: list[list[str]] = []
    capture = gta_input.capture

    def fetch(argv: list[str], **kwargs: object) -> object:
        if "fetch" in argv:
            fetched.append(argv[argv.index("fetch") + 2 :])
            return subprocess.CompletedProcess(argv, 0, "", "")
        return capture(argv, **kwargs)

    monkeypatch.setattr(gta_input, "capture", fetch)

    assert gta_input.pinned_commit(gated) == "a" * 40
    assert gta_input.pinned_commit(git(shared, "rev-parse", "HEAD").strip()) == "b" * 40
    assert gta_input.fleet_input(gated)["source"] == {
        "git": (tmp_path / "gta.git").as_posix(),
        "rev": "a" * 40,
    }
    assert fetched == [["git@example.invalid:HisQu/GTA-committed.git", "a" * 40]]


# Spec: Sol r3 on slice 1 (31 Oct 2026): a gated commit whose schema is empty is refused; its
# pin is never taken from this checkout's file instead.
def test_an_empty_schema_at_the_gated_commit_is_refused(
    shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gta_input = importlib.import_module("gate_runner.gta_input")
    (shared / gta_input.SCHEMA_PATH).parent.mkdir(parents=True, exist_ok=True)
    commit(shared, gta_input.SCHEMA_PATH, "")
    monkeypatch.setattr(gta_input, "ROOT", shared)

    with pytest.raises(gta_input.GateError, match="to read the pinned GTA from"):
        gta_input.pinned_requirement(git(shared, "rev-parse", "HEAD").strip())
