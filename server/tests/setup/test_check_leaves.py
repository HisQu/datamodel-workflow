"""`just check-leaves` runs each recipe `just check-except-server-tests` stands for once, in its
order, past any failure, and fails if one failed, so a builder finds every failing check in one
round. The script is loaded from the repository's `scripts/` folder; it needs `just`."""

from __future__ import annotations

import importlib
import shutil
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "check_leaves.py"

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


@pytest.fixture
def check_leaves() -> ModuleType:
    sys.path.insert(0, str(SCRIPT.parent))
    return importlib.import_module("check_leaves")


# Spec: check-recipes brief: one command runs every leaf once, in the recipe's order, without
# stopping at a failure, reports each leaf's exit code, and exits non-zero if any failed.
@pytest.mark.skipif(shutil.which("just") is None, reason="needs just")
def test_every_leaf_runs_past_a_failure_and_the_run_fails(
    check_leaves: ModuleType, tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "justfile").write_bytes(JUSTFILE.encode())

    assert check_leaves.run_leaves(tmp_path) == 1

    output = capfd.readouterr().out
    assert output.count("first-ran") == 1
    assert "last-ran" in output
    table = output[output.index("leaf by leaf") :].splitlines()
    assert "1 of 3 failed" in table[0]
    rows = [line.split() for line in table[2:]]  # exit, seconds, recipe, FAILED
    assert [(row[0], row[2:]) for row in rows] == [
        ("0", ["check-first"]),
        ("3", ["check-broken", "FAILED"]),
        ("0", ["check-last"]),
    ]
