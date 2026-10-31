# ruff: noqa: T201
"""`just gate-clean`: remove what gates that died hard left behind, by their run labels."""

from __future__ import annotations

import argparse
import sys
import time
from datetime import UTC, datetime
from typing import Final

from .common import RUN_LABEL, GateError, tool
from .runs import LeftoverRun, leftover_runs, remove_run

DEFAULT_AGE_HOURS: Final = 4.0


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(
        description=(
            f"List gate runs whose Docker resources ({RUN_LABEL} label) outlived them, "
            "and remove them after confirmation."
        )
    )
    parser.add_argument(
        "--older-than",
        type=float,
        default=DEFAULT_AGE_HOURS,
        metavar="HOURS",
        help=f"only runs started this many hours ago or earlier (default {DEFAULT_AGE_HOURS:g})",
    )
    parser.add_argument("--yes", action="store_true", help="remove without asking")
    arguments = parser.parse_args(argv)
    try:
        return clean(arguments)
    except GateError as error:
        print(f"\nGATE-CLEAN FAILED: {error}", file=sys.stderr)
        return 1


def stale_runs(runs: list[LeftoverRun], older_than_hours: float) -> list[LeftoverRun]:
    """Of the runs whose labelled resources outlived them, those started this many hours ago or
    more: the one selection `just gate-clean` and a gate on Windows use."""
    now = time.time()
    return [run for run in runs if run.is_older_than(older_than_hours * 3600, now)]


def clean(arguments: argparse.Namespace) -> int:
    docker = tool("docker")
    runs = leftover_runs(docker)
    stale = stale_runs(runs, arguments.older_than)
    if len(runs) > len(stale):
        print(f"Kept {len(runs) - len(stale)} run(s) younger than {arguments.older_than:g} h.")
    if not stale:
        print("No stale gate runs.")
        return 0
    print("Stale gate runs:")
    for run in stale:
        assert run.started is not None  # noqa: S101 - is_older_than needs it
        started = datetime.fromtimestamp(run.started, UTC).strftime("%Y-%m-%d %H:%M UTC")
        kinds = ", ".join(f"{kind} {identifier[:12]}" for kind, identifier in run.resources)
        print(f"  {run.run_id}, started {started}: {kinds}")
    if not arguments.yes and not confirmed("Remove them? [y/N] "):
        print("Nothing removed.")
        return 0
    errors = [error for run in stale for error in remove_run(docker, run.run_id)]
    if errors:
        raise GateError("; ".join(errors))
    print(f"Removed {len(stale)} stale gate run(s).")
    return 0


def confirmed(question: str) -> bool:
    try:
        return input(question).strip().lower() in {"y", "yes"}
    except EOFError:
        return False
