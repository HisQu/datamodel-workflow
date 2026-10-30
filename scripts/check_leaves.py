# ruff: noqa: T201
"""`just check-leaves` (also `just check-except-server-tests`): each static check, the leaves of
the justfile's `_static-checks`, run once in its order, without stopping at a failure, so one round
finds every failing check. `just verify` leaves out the database-free server suite
(`--without-server-tests`), stopping at the first failure (`--stop-at-first-failure`).

The gate's static checks run them (gate_runner/static_checks.py), here in the working tree
and past failures; each one's exit code is printed when it fails and in a table at the end.
Any failure makes the exit code 1. A leaf that already passed for this exact tree is skipped
(scripts/static_passes.py); `--no-reuse` runs every included leaf again."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Final

from gate_runner.common import ROOT, GateError
from gate_runner.phases import PhaseLog, PhaseStatus, Scope
from gate_runner.static_checks import SERVER_TESTS_RECIPE, check_recipes, run_static_checks
from static_passes import passes, record_outcomes
from tree_guard import tree_state

RUN_ID: Final = "check-leaves"
WORKING_TREE: Final = "working tree"
"""In place of a commit: the checks run on the files as they are, not on a snapshot."""


def run_leaves(
    directory: Path,
    *,
    keep_going: bool = True,
    reuse: bool = True,
    without_server_tests: bool = False,
) -> int:
    start = tree_state(directory)
    reused = passes(directory, start) if reuse else {}
    leaves = [
        leaf
        for leaf in check_recipes(directory)
        if not (without_server_tests and leaf == SERVER_TESTS_RECIPE)
    ]
    if reused:
        print(
            f"Static checks passed for this tree at {max(reused.values())}; skipped: "
            f"{', '.join(leaf for leaf in leaves if leaf in reused)}.",
            flush=True,
        )
    phases = PhaseLog(RUN_ID, WORKING_TREE, Scope.STATIC_ONLY)
    try:
        run_static_checks(
            directory,
            phases,
            keep_going=keep_going,
            recipes=[leaf for leaf in leaves if leaf not in reused],
        )
    except GateError as failure:
        verdict = str(failure)
    else:
        verdict = "passed"
    # A pass counts for the tree it ran on only; tree_guard.py fails a run whose tree moved.
    if tree_state(directory) == start:
        outcomes = {
            status: [p.name for p in phases.phases if p.status is status] for status in PhaseStatus
        }
        record_outcomes(
            directory, start, outcomes[PhaseStatus.PASSED], outcomes[PhaseStatus.FAILED]
        )
    print(f"\nThe static checks, leaf by leaf: {verdict}")
    print(f"{'exit':>4}  {'seconds':>7}  recipe")
    ran = {phase.name: phase for phase in phases.phases}
    for leaf in leaves:
        if leaf in reused:
            print(f"{'-':>4}  {'-':>7}  {leaf}  skipped, passed at {reused[leaf]}")
        elif (phase := ran.get(leaf)) is not None:
            failed = "  FAILED" if phase.status is PhaseStatus.FAILED else ""
            print(f"{phase.exit_code!s:>4}  {phase.wall_seconds or 0:>7.0f}  {leaf}{failed}")
    return 0 if verdict == "passed" else 1


def main() -> int:
    # The checks print UTF-8; a redirected Windows console would encode it as cp1252 (as cli.py).
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--directory", type=Path, default=ROOT, help="the checkout whose justfile to run"
    )
    parser.add_argument(
        "--stop-at-first-failure", action="store_true", help="as just does (`just verify`)"
    )
    parser.add_argument("--no-reuse", action="store_true", help="run every included leaf again")
    parser.add_argument(
        "--without-server-tests",
        action="store_true",
        help="leave out the database-free server suite (`just verify`)",
    )
    arguments = parser.parse_args()
    return run_leaves(
        arguments.directory,
        keep_going=not arguments.stop_at_first_failure,
        reuse=not arguments.no_reuse,
        without_server_tests=arguments.without_server_tests,
    )


if __name__ == "__main__":
    sys.exit(main())
