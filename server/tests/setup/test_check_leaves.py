"""`just check-leaves` runs each recipe `just check-except-server-tests` stands for once, in its
order, past any failure, and fails if one failed, so a builder finds every failing check in one
round; the gate runs the same recipes the same way but stops at the first failure, as just does.
The scripts are loaded from the repository's `scripts/` folder; they need `just`."""

from __future__ import annotations

import importlib
import io
import shutil
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPTS: Final = REPOSITORY / "scripts"

# The real justfile's shape: an aggregate of leaves and of a nested aggregate, a failing leaf
# in the middle. `exit` and `echo` mean the same in sh and PowerShell.
JUSTFILE: Final = """set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

check-except-server-tests: check-first check-group check-last

check-group: check-broken check-first

check-first:
    echo first-ran

check-broken:
    exit 3

check-last:
    echo last-ran
"""

pytestmark = pytest.mark.skipif(shutil.which("just") is None, reason="needs just")


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    sys.path.insert(0, str(SCRIPTS))
    (tmp_path / "justfile").write_bytes(JUSTFILE.encode())
    return tmp_path


# Spec: check-recipes brief: one command runs every leaf once, in the recipe's order, without
# stopping at a failure, reports each leaf's exit code, and exits non-zero if any failed.
def test_every_leaf_runs_past_a_failure_and_the_run_fails(
    checkout: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    check_leaves: ModuleType = importlib.import_module("check_leaves")

    assert check_leaves.run_leaves(checkout) == 1

    output = capfd.readouterr().out
    table = output[output.index("leaf by leaf") :].splitlines()
    assert table[0].endswith("1 of 3 recipes failed: check-broken")
    rows = [line.split() for line in table[2:]]  # exit, seconds, recipe, FAILED
    assert [(row[0], row[2:]) for row in rows] == [
        ("0", ["check-first"]),
        ("3", ["check-broken", "FAILED"]),
        ("0", ["check-last"]),
    ]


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
