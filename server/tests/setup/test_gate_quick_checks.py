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
# each is a leaf of `_static-checks`, in its order. The orchestrator, 2 Nov 2026 (tooling
# follow-ups, item 2): check-json-layout joins them, so a locale edit out of the layout fails
# before anything is submitted (two leads lost a gate run to it that day). The orchestrator,
# 4 Nov 2026: the bare-"model" check covers the seed items' screen texts as a static check; it
# reads files on plain Node, so it is quick and a seed item's bare "model" fails before a gate.
# The orchestrator, 4 Nov 2026: check-core-boundary and check-distribution join them (bare Python,
# about 11 s each), so a project name in platform source fails on the PC, not after a full
# submit (dmw-gate-static-e3d0c70a-fc80 and the designer's earlier gate, the same day).
def test_the_quick_leaves_are_marked_static_leaves_in_their_order(cli: ModuleType) -> None:
    leaves = cli.check_recipes(REPOSITORY)
    quick = cli.check_recipes(REPOSITORY, group=cli.QUICK_GROUP)

    assert {
        "check-file-size",
        "check-code-map",
        "check-one-owner",
        "check-json-layout",
        "check-model-wording",
        "check-core-boundary",
        "check-distribution",
    } <= set(quick)
    assert quick == [leaf for leaf in leaves if leaf in quick]
    # They need no installed packages: these read the frontend's or the server's.
    assert not {"check-typing-escapes", "check-process-model"} & set(quick)


def completed(stdout: str) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(["git"], 0, stdout, "")


# Spec: the orchestrator, 31 Oct 2026: the checks see the committed tip, in place when the tree
# holds nothing uncommitted, else an archive of the tip (builders gate while still editing); a
# failure refuses the gate before anything is submitted, naming each failed leaf. The gate-reattach
# brief, 7 Nov 2026: a tip that is not HEAD (`--at`) is checked in its archive too.
@pytest.mark.parametrize(
    ("status", "head", "archived"),
    [
        ("", FICTIONAL_COMMIT, False),
        ("?? notes.txt\n", FICTIONAL_COMMIT, True),
        ("", "f" * 40, True),
    ],
)
@pytest.mark.parametrize("fails", [False, True])
def test_quick_checks_run_on_the_committed_tip_and_refuse_on_a_failure(
    cli: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    status: str,
    head: str,
    *,
    archived: bool,
    fails: bool,
) -> None:
    snapshots: list[tuple[Path, str]] = []
    ran_in: list[Path] = []
    monkeypatch.setattr(cli, "head", lambda **_: head)

    def run_static_checks(tree: Path, _phases: object, **_kwargs: object) -> None:
        ran_in.append(tree)
        if fails:
            message = "1 of 1 recipes failed: check-file-size"
            raise cli.GateError(message)

    monkeypatch.setattr(cli, "capture", lambda *_args, **_kwargs: completed(status))
    monkeypatch.setattr(
        cli, "prepare_snapshot", lambda tree, tip, _base: snapshots.append((tree, tip))
    )
    monkeypatch.setattr(cli, "check_recipes", lambda _tree, **_kwargs: ["check-file-size"])
    monkeypatch.setattr(cli, "run_static_checks", run_static_checks)

    if fails:
        with pytest.raises(cli.GateError, match="nothing was submitted: 1 of 1 recipes failed"):
            cli.quick_checks(FICTIONAL_COMMIT, None)
        assert "leaf by leaf" in capsys.readouterr().out
    else:
        cli.quick_checks(FICTIONAL_COMMIT, None)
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
        stages_at_tip=set(),
        focused_tests=(),
        server_tests=frozenset(),
        packaged_in_full_gate=False,
        tray_in_full_gate=False,
        change=SimpleNamespace(base="1" * 40),
    )
    monkeypatch.setattr(cli.levels, "classified", lambda *_args: found)
    monkeypatch.setattr(cli, "gated_commit", lambda *_args: FICTIONAL_COMMIT)
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: "fleet")

    def quick_checks(_tip: str, _base: str | None) -> None:
        events.append("quick checks")
        if fails:
            message = "the quick checks failed on this PC, so nothing was submitted"
            raise cli.GateError(message)

    monkeypatch.setattr(cli, "quick_checks", quick_checks)

    def run_set(*_args: object, **_options: object) -> int:
        events.append("submitted")
        return 0

    monkeypatch.setattr(cli.fleet_set, "run_set", run_set)

    refused = checked and fails
    assert cli.main(argv) == (1 if refused else 0)
    if refused:
        assert events == ["quick checks"]
    else:
        assert events == (["quick checks", "submitted"] if checked else ["submitted"])


# Spec: the orchestrator, 31 Oct 2026 (QL-G1: dmw-gate-focused-a3d4c5a6-da02 started a focused job
# for `server/tests/...`, which pytest under server/ found nothing at, exit 5): a --tests path
# that names nothing under server/ at the tip is refused before anything runs or is submitted,
# naming the path relative to server/ when that one exists; a pytest node id names its file.
@pytest.mark.parametrize(
    ("tests", "refused", "hint"),
    [
        (["tests/api/test_a.py"], False, None),
        (["tests/api/test_a.py::test_one", "tests/api"], False, None),
        (["tests\\api\\test_a.py"], False, None),
        (["server/tests/api/test_a.py"], True, "relative to server/: tests/api/test_a.py"),
        (["tests/api/test_nowhere.py"], True, None),
    ],
)
def test_named_tests_that_name_nothing_under_server_are_refused_first(
    cli: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tests: list[str],
    *,
    refused: bool,
    hint: str | None,
) -> None:
    tracked = {"server/tests/api", "server/tests/api/test_a.py"}
    ran: list[str] = []
    monkeypatch.setattr(cli, "tracked_at", lambda _tip, name: name in tracked)
    monkeypatch.setattr(cli, "head", lambda **_: FICTIONAL_COMMIT)
    monkeypatch.setattr(cli.levels, "resolved", lambda *_args: None)
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: None)

    def local_gate(unit: SimpleNamespace, **_kwargs: object) -> int:
        ran.append(unit.lane)
        # What pytest gets: paths with `/`, as a Linux job reads them (Sol r1 on QL-G1).
        assert all("\\" not in test for test in unit.tests)
        return 0

    monkeypatch.setattr(cli, "local_gate", local_gate)

    assert cli.main(["--tests", *tests]) == (1 if refused else 0)

    # A named folder holding the shipped library's modules runs them apart
    # (selection.LIBRARY_APART).
    apart = ["server"] if "tests/api" in tests else []
    assert ran == ([] if refused else ["focused", *apart])
    error = capsys.readouterr().err
    if refused:
        assert "names nothing under server/" in error
        assert (hint in error) if hint else ("relative to server/" not in error)
