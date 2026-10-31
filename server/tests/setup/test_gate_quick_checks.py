"""A builder's `just gate` runs the static leaves that take seconds on its own PC before it submits
anything (S8 slice 2h, 31 Oct 2026): four builders lost a fleet round each to check-file-size
alone, and text lessons failed four times. The leaves are marked `[group('quick')]` in the justfile
beside `_static-checks`, so there is no second list."""

from __future__ import annotations

import importlib
import subprocess
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from tests.setup.gate_support import FICTIONAL_COMMIT, REPOSITORY

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType


@pytest.fixture
def cli() -> ModuleType:
    return importlib.import_module("gate_runner.cli")


# Spec: the orchestrator, 31 Oct 2026: the quick leaves are the static checks that take seconds
# and need no installed packages, at least check-file-size, the code map and the one-owner check;
# each is a leaf of `_static-checks`, in its order.
def test_the_quick_leaves_are_marked_static_leaves_in_their_order(cli: ModuleType) -> None:
    leaves = cli.check_recipes(REPOSITORY)
    quick = cli.check_recipes(REPOSITORY, group=cli.QUICK_GROUP)

    assert {"check-file-size", "check-code-map", "check-one-owner"} <= set(quick)
    assert quick == [leaf for leaf in leaves if leaf in quick]
    # They need no installed packages: these read the frontend's or the server's.
    assert not {"check-typing-escapes", "check-json-layout", "check-process-model"} & set(quick)


def completed(stdout: str) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(["git"], 0, stdout, "")


# Spec: the orchestrator, 31 Oct 2026: the checks see the committed tip, in place when the tree
# holds nothing uncommitted, else an archive of the tip (builders gate while still editing); a
# failure refuses the gate before anything is submitted, naming each failed leaf.
@pytest.mark.parametrize(("status", "archived"), [("", False), ("?? notes.txt\n", True)])
@pytest.mark.parametrize("fails", [False, True])
def test_quick_checks_run_on_the_committed_tip_and_refuse_on_a_failure(
    cli: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    status: str,
    *,
    archived: bool,
    fails: bool,
) -> None:
    snapshots: list[tuple[Path, str]] = []
    ran_in: list[Path] = []

    def run_static_checks(tree: Path, _phases: object, **_kwargs: object) -> None:
        ran_in.append(tree)
        if fails:
            message = "1 of 1 recipes failed: check-file-size"
            raise cli.GateError(message)

    monkeypatch.setattr(cli, "capture", lambda *_args, **_kwargs: completed(status))
    monkeypatch.setattr(cli, "prepare_snapshot", lambda tree, tip: snapshots.append((tree, tip)))
    monkeypatch.setattr(cli, "check_recipes", lambda _tree, **_kwargs: ["check-file-size"])
    monkeypatch.setattr(cli, "run_static_checks", run_static_checks)

    if fails:
        with pytest.raises(cli.GateError, match="nothing was submitted: 1 of 1 recipes failed"):
            cli.quick_checks(FICTIONAL_COMMIT)
        assert "leaf by leaf" in capsys.readouterr().out
    else:
        cli.quick_checks(FICTIONAL_COMMIT)
    if archived:
        ((tree, tip),) = snapshots
        assert (ran_in, tip) == ([tree], FICTIONAL_COMMIT)
    else:
        assert (snapshots, ran_in) == ([], [cli.ROOT])


# Spec: the orchestrator, 31 Oct 2026: a builder's fleet gate runs the quick checks before it
# submits, and submits nothing when they fail; a merge gate's branches passed them already.
@pytest.mark.parametrize(
    ("argv", "checked"),
    [([], True), (["--purpose", "build"], True), (["--purpose", "merge", "--decides", "x"], False)],
)
@pytest.mark.parametrize("fails", [False, True])
def test_a_builders_fleet_gate_checks_before_it_submits(
    cli: ModuleType, monkeypatch: pytest.MonkeyPatch, argv: list[str], *, checked: bool, fails: bool
) -> None:
    events: list[str] = []
    monkeypatch.setattr(cli, "head", lambda **_: FICTIONAL_COMMIT)
    monkeypatch.setattr(cli.levels, "resolved", lambda *_args: "1" * 40)
    monkeypatch.setattr(cli, "contains", lambda *_args: True)
    monkeypatch.setattr(cli, "stale_gate_code", lambda *_args: [])
    found = SimpleNamespace(
        stages_at_tip=set(), focused_tests=(), packaged_in_full_gate=False, tray_in_full_gate=False
    )
    monkeypatch.setattr(cli.levels, "classified", lambda *_args: found)
    monkeypatch.setattr(cli, "gated_commit", lambda *_args: FICTIONAL_COMMIT)
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: "fleet")

    def quick_checks(_tip: str) -> None:
        events.append("quick checks")
        if fails:
            message = "the quick checks failed on this PC, so nothing was submitted"
            raise cli.GateError(message)

    monkeypatch.setattr(cli, "quick_checks", quick_checks)

    def run_set(*_args: object) -> int:
        events.append("submitted")
        return 0

    monkeypatch.setattr(cli.fleet, "run_set", run_set)

    refused = checked and fails
    assert cli.main(argv) == (1 if refused else 0)
    if refused:
        assert events == ["quick checks"]
    else:
        assert events == (["quick checks", "submitted"] if checked else ["submitted"])
