# ruff: noqa: T201
"""`just check-leaves`: each recipe `just check-except-server-tests` stands for, run once in its
order, without stopping at a failure, so one round finds every failing check.

The gate's static checks run them (gate_runner/static_checks.py), here in the working tree
and past failures; each one's exit code is printed when it fails and in a table at the end.
Any failure makes the exit code 1."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Final

from gate_runner.common import CHECK_RECIPE, ROOT, GateError
from gate_runner.phases import PhaseLog, PhaseStatus, Scope
from gate_runner.static_checks import run_static_checks

RUN_ID: Final = "check-leaves"
WORKING_TREE: Final = "working tree"
"""In place of a commit: the checks run on the files as they are, not on a snapshot."""


def run_leaves(directory: Path) -> int:
    phases = PhaseLog(RUN_ID, WORKING_TREE, Scope.STATIC_ONLY)
    try:
        run_static_checks(directory, phases, keep_going=True)
    except GateError as failure:
        verdict = str(failure)
    else:
        verdict = "passed"
    print(f"\njust {CHECK_RECIPE}, leaf by leaf: {verdict}")
    print(f"{'exit':>4}  {'seconds':>7}  recipe")
    for phase in phases.phases:
        failed = "  FAILED" if phase.status is PhaseStatus.FAILED else ""
        print(f"{phase.exit_code!s:>4}  {phase.wall_seconds or 0:>7.0f}  {phase.name}{failed}")
    return 0 if verdict == "passed" else 1


def main() -> int:
    # The checks print UTF-8; a redirected Windows console would encode it as cp1252 (as cli.py).
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--directory", type=Path, default=ROOT, help="the checkout whose justfile to run"
    )
    return run_leaves(parser.parse_args().directory)


if __name__ == "__main__":
    sys.exit(main())
