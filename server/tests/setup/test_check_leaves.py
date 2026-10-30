"""`just check-leaves` runs each static check, the leaves of `_static-checks`, once, in its order,
past any failure, and fails if one failed, so a builder finds every failing check in one round; it
skips a leaf that passed for the same tree. The gate runs the same recipes the same way but stops
at the first failure, as just does, and never skips. The scripts are loaded from the repository's
`scripts/` folder; they need `just` and git."""

from __future__ import annotations

import importlib
import io
import shutil
import subprocess
import sys
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType


# The real justfile's shape: an aggregate of leaves and of a nested aggregate, a failing leaf
# in the middle. `exit` and `echo` mean the same in sh and PowerShell.
JUSTFILE: Final = """set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

_static-checks: check-first check-group check-last

check-group: check-broken check-first

check-first:
    echo first-ran

check-broken:
    exit 3

check-last:
    echo last-ran
"""

pytestmark = pytest.mark.skipif(shutil.which("just") is None, reason="needs just")


def git(checkout: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=checkout, check=True, capture_output=True)  # noqa: S603, S607


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """A committed checkout; its `.local/`, where the pass record lives, is ignored, as here."""
    (tmp_path / "justfile").write_bytes(JUSTFILE.encode())
    (tmp_path / ".gitignore").write_bytes(b".local/\n")
    git(tmp_path, "init", "--quiet")
    git(tmp_path, "config", "user.email", "builder@example.invalid")
    git(tmp_path, "config", "user.name", "Fictional Builder")
    git(tmp_path, "add", "justfile", ".gitignore")
    git(tmp_path, "commit", "--quiet", "-m", "fictional")
    return tmp_path


def table(output: str) -> list[tuple[str, list[str]]]:
    """The summary's rows: exit code (`-` if skipped), then the recipe and its notes."""
    lines = output[output.index("leaf by leaf") :].splitlines()
    return [(row[0], row[2:]) for row in (line.split() for line in lines[2:])]


# Spec: check-recipes brief: one command runs every leaf once, in the recipe's order, without
# stopping at a failure, reports each leaf's exit code, and exits non-zero if any failed.
def test_every_leaf_runs_past_a_failure_and_the_run_fails(
    checkout: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    check_leaves: ModuleType = importlib.import_module("check_leaves")

    assert check_leaves.run_leaves(checkout) == 1

    output = capfd.readouterr().out
    assert "1 of 3 recipes failed: check-broken" in output
    assert table(output) == [
        ("0", ["check-first"]),
        ("3", ["check-broken", "FAILED"]),
        ("0", ["check-last"]),
    ]


# Spec: F1 (30 Oct): repeatable --skip omits exactly the named leaves; no option runs all.
def test_cli_skip_is_repeatable_and_no_skip_runs_every_leaf(checkout: Path) -> None:
    check_leaves: ModuleType = importlib.import_module("check_leaves")
    server_tests = importlib.import_module("gate_runner.static_checks").SERVER_TESTS_RECIPE
    (checkout / "justfile").write_bytes(JUSTFILE.replace("check-broken", server_tests).encode())
    command = [sys.executable, check_leaves.__file__, "--directory", str(checkout)]
    skipped = subprocess.run(  # noqa: S603 - the real CLI on the fictional checkout
        [*command, "--skip", server_tests, "--skip", "check-last"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert skipped.returncode == 0, skipped.stderr
    assert table(skipped.stdout) == [("0", ["check-first"])]
    unskipped = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    assert unskipped.returncode == 1
    assert [code for code, _ in table(unskipped.stdout)] == ["-", "3", "0"]


# Spec: F1 (30 Oct): an omitted leaf earns no pass; a later ordinary run still executes it.
def test_a_skipped_leaf_is_not_recorded_as_passed(
    checkout: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    check_leaves: ModuleType = importlib.import_module("check_leaves")
    assert check_leaves.run_leaves(checkout, skip=("check-first",)) == 1
    assert [code for code, _ in table(capfd.readouterr().out)] == ["3", "0"]
    state = importlib.import_module("tree_guard").tree_state(checkout)
    assert list(importlib.import_module("static_passes").passes(checkout, state)) == ["check-last"]
    assert check_leaves.run_leaves(checkout) == 1
    assert [code for code, _ in table(capfd.readouterr().out)] == ["0", "3", "-"]


# Spec: check-run-guard brief (gate-time audit P2): a leaf that passed for this exact tree is
# skipped and the run says so; a failed leaf, a changed tree or --no-reuse runs it again.
def test_a_pass_is_reused_for_the_same_tree_only(
    checkout: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    check_leaves: ModuleType = importlib.import_module("check_leaves")
    check_leaves.run_leaves(checkout)
    capfd.readouterr()

    assert check_leaves.run_leaves(checkout) == 1
    output = capfd.readouterr().out
    assert "Static checks passed for this tree at " in output
    skipped = table(output)
    assert [(code, notes[:2]) for code, notes in skipped] == [
        ("-", ["check-first", "skipped,"]),
        ("3", ["check-broken", "FAILED"]),
        ("-", ["check-last", "skipped,"]),
    ]

    (checkout / "justfile").write_bytes(JUSTFILE.encode() + b"\n")
    check_leaves.run_leaves(checkout)
    assert [code for code, _ in table(capfd.readouterr().out)] == ["0", "3", "0"]

    check_leaves.run_leaves(checkout, reuse=False)
    assert [code for code, _ in table(capfd.readouterr().out)] == ["0", "3", "0"]


# Spec: check-run-guard review round 1: a leaf that fails loses its pass, also on the same tree.
def test_a_failed_leaf_loses_its_pass(checkout: Path) -> None:
    static_passes: ModuleType = importlib.import_module("static_passes")
    state = importlib.import_module("tree_guard").tree_state(checkout)
    static_passes.record_outcomes(checkout, state, ["check-first", "check-last"], [])

    static_passes.record_outcomes(checkout, state, [], ["check-first"])

    assert list(static_passes.passes(checkout, state)) == ["check-last"]


# Spec: check-run-guard review round 1: a pass counts only in the same check context: a variable
# that steers the checks' tools (PYTEST_ADDOPTS=--collect-only, say) runs every leaf again.
def test_a_pass_counts_only_in_the_same_check_context(
    checkout: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    static_passes: ModuleType = importlib.import_module("static_passes")
    state = importlib.import_module("tree_guard").tree_state(checkout)
    monkeypatch.setenv("PYTEST_ADDOPTS", "--collect-only")
    static_passes.record_outcomes(checkout, state, ["check-first"], [])
    assert list(static_passes.passes(checkout, state)) == ["check-first"]

    monkeypatch.delenv("PYTEST_ADDOPTS")

    assert static_passes.passes(checkout, state) == {}


# Spec: gate_runner/static_checks.py: the gate's static checks end at the first failure, as in just.
def test_the_gate_stops_at_the_first_failing_leaf(checkout: Path) -> None:
    static_checks: ModuleType = importlib.import_module("gate_runner.static_checks")
    phases: ModuleType = importlib.import_module("gate_runner.phases")
    log = phases.PhaseLog("dmw-gate-0000abcd", "0000abc", phases.Scope.STATIC_ONLY)

    with pytest.raises(static_checks.GateError, match="exit 3"):
        static_checks.run_static_checks(checkout, log, io.StringIO())

    assert [(phase.name, phase.exit_code) for phase in log.phases] == [
        ("check-first", 0),
        ("check-broken", 3),
    ]


# Spec: orchestrator's decision of 28 Oct: the gate never reuses a static pass; it runs every
# leaf on its snapshot, whatever the record says.
def test_the_gate_runs_every_leaf_whatever_the_record_says(checkout: Path) -> None:
    static_checks: ModuleType = importlib.import_module("gate_runner.static_checks")
    phases: ModuleType = importlib.import_module("gate_runner.phases")
    static_passes: ModuleType = importlib.import_module("static_passes")
    state = importlib.import_module("tree_guard").tree_state(checkout)
    leaves = ["check-first", "check-broken", "check-last"]
    static_passes.record_outcomes(checkout, state, leaves, [])
    assert list(static_passes.passes(checkout, state)) == leaves
    log = phases.PhaseLog("dmw-gate-0000abcd", "0000abc", phases.Scope.STATIC_ONLY)

    with pytest.raises(static_checks.GateError, match="exit 3"):
        static_checks.run_static_checks(checkout, log, io.StringIO())

    assert [phase.name for phase in log.phases] == ["check-first", "check-broken"]
