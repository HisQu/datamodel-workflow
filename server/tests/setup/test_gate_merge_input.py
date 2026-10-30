"""What a fleet gate checks (PI-5): HEAD when it contains origin/v2, else HEAD merged onto it, as a
pull request's merge ref, made without refs; a merge gate refuses a HEAD that lacks origin/v2, on
the fleet and in its local fallback alike. Fictional repositories only; no fleet job."""

from __future__ import annotations

import dataclasses
import importlib
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import commit, git

if TYPE_CHECKING:
    import argparse
    from pathlib import Path

REFUSALS = {
    "conflict": "notes.txt",
    "stale-merge": "merge origin/v2 first",
    "stale-merge-here": "merge origin/v2 first",
}


# Spec: F2 refuses, before any work, a full gate that would run the tray stage on a Linux host:
# a Linux fleet target, or this host for a local run (F2 Sol r1 S1). A static gate has no tray
# stage, so it goes ahead, as does a full gate without tray changes or on Windows.
@pytest.mark.parametrize(
    ("argv", "tray", "linux_here", "refused"),
    [
        (["--on", "linux-full", "--purpose", "build"], "run", False, True),
        (["--on", "linux-full", "--purpose", "build"], "skip", False, False),
        (["--on", "linux"], "run", False, False),
        (["--local"], "run", True, True),
        (["--local", "--static-only"], "run", True, False),
        (["--local"], "run", False, False),
    ],
)
def test_a_linux_host_never_runs_the_tray_stage(
    monkeypatch: pytest.MonkeyPatch, argv: list[str], tray: str, *, linux_here: bool, refused: bool
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    here = dataclasses.replace(cli.fleet.TARGETS["this-pc"], linux=linux_here)
    monkeypatch.setitem(cli.fleet.TARGETS, "this-pc", here)
    arguments = cli.parser().parse_args([*argv, "--check-tray", tray])
    if not arguments.local:
        arguments = cli.with_target_options(arguments)
    if refused:
        with pytest.raises(cli.GateError, match="--on this-pc"):
            cli.refuse_unrunnable_options(arguments)
    else:
        cli.refuse_unrunnable_options(arguments)


# Spec: F2: the submitting checkout selects the tray stage (cli.main) and the fleet job's step
# carries the choice; the job's own gate, on a Linux host whose snapshot has no origin/v2, uses
# it and never selects again, so a fleet gate without tray changes is not refused there.
def test_a_fleet_job_keeps_the_tray_choice_it_was_given(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    fleet = importlib.import_module("gate_runner.fleet")
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda: {"name": "gta"})
    submitted = cli.parser().parse_args(["--on", "linux-full", "--purpose", "build"])
    submitted.packaged_install, submitted.check_tray = "skip", "skip"
    spec = fleet.job("linux-full", "0" * 40, tmp_path, cli.forwarded(submitted), None)
    steps = spec["steps"]
    assert isinstance(steps, list)
    (step,) = steps
    on_the_worker = step[step.index("scripts/gate.py") + 1 :]
    linux = dataclasses.replace(fleet.TARGETS["this-pc"], linux=True)
    monkeypatch.setitem(fleet.TARGETS, "this-pc", linux)
    monkeypatch.setattr(cli.levels, "classified", lambda: None)  # would select the tray stage
    monkeypatch.setenv("FLEET_OUT", str(tmp_path))
    gated: list[str] = []
    monkeypatch.setattr(cli, "local_gate", lambda arguments: gated.append(arguments.check_tray))
    cli.main(on_the_worker)
    assert gated == ["skip"]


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
    monkeypatch.setattr(cli.levels, "tray_in_full_gate", lambda: False)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: None if state.endswith("here") else "fleet")
    inputs: list[str] = []

    def job(_target: str, rev: str, *_args: object, **_kwargs: object) -> dict[str, object]:
        inputs.append(rev)
        return {}

    def local_gate(_arguments: argparse.Namespace) -> int:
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
    preflight = cli.refuse_unrunnable_options
    inputs: list[str] = []

    def preflight_then_fetch(arguments: argparse.Namespace) -> None:
        preflight(arguments)
        git(shared, "update-ref", "refs/remotes/origin/v2", moved)

    def job(_target: str, rev: str, *_args: object, **_kwargs: object) -> dict[str, object]:
        inputs.append(rev)
        return {}

    monkeypatch.setattr(cli, "ROOT", shared)
    monkeypatch.setattr(cli, "head", lambda **_: tip)
    monkeypatch.setattr(cli.levels, "tray_in_full_gate", lambda: False)  # no tray change
    monkeypatch.setattr(cli, "refuse_unrunnable_options", preflight_then_fetch)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setattr(fleet, "job", job)

    assert cli.main(["--dry-run", "--purpose", "merge", "--decides", "a fictional batch"]) == 0
    assert inputs == [tip]
