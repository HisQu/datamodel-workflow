# ruff: noqa: T201
"""Gate command line: the options, read once into a typed request, and the routing of its unit
(plan.py) to a fleet job or this host."""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from typing import TYPE_CHECKING

from . import fleet, levels, plan
from .common import ROOT, GateError, capture, default_workers, head, run, tool
from .local_run import local_gate

if TYPE_CHECKING:
    from collections.abc import Callable

DEFAULT_DEADLINE_MINUTES = 180


def positive_integer(text: str) -> int:
    value = int(text)
    if value < 1:
        message = f"{value} is not a positive number"
        raise argparse.ArgumentTypeError(message)
    return value


def parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "The gate before a push: `just check` on a clean snapshot of HEAD, with every "
            "database and\nrequired exchange test run once, with explicit opt-in exclusions. "
            "It runs as a fleet job\n(scripts/gate_runner/fleet.py), here only with --local or "
            "when the fleet can't be reached.\nA fleet gate whose HEAD lacks origin/v2 checks "
            "HEAD merged onto it; --purpose merge refuses such a HEAD."
        )
    )
    parser.add_argument("--dry-run", action="store_true", help="print the plan, start nothing")
    parser.add_argument(
        "--plan",
        action="store_true",
        help="print HEAD's change level against origin/v2, its L3 triggers, the stages its paths "
        "select, its focused tests and what the level asks (scripts/gate_runner/levels.py); "
        "start nothing",
    )
    parser.add_argument(
        "--raise",
        dest="raise_to",
        choices=[level.name for level in levels.Level if level is not levels.Level.L0],
        help="with --plan and --reason: raise the computed level, never lower it",
    )
    parser.add_argument("--reason", help="with --raise: why the change asks more than its paths")
    parser.add_argument("--only-mongo", action="store_true", help="leave out the exchange stack")
    parser.add_argument(
        "--tests", nargs="+", metavar="PATH", help="server test paths; no other check"
    )
    parser.add_argument("--clean", action="store_true", help="delete the snapshot afterwards")
    parser.add_argument(
        "--workers",
        type=positive_integer,
        help=(
            "pytest-xdist workers for the server tests (default: half the CPUs here, "
            f"{default_workers()}; in a fleet job, the cores it asks for)"
        ),
    )
    parser.add_argument(
        "--local", action="store_true", help="run the lane here, not as a fleet job"
    )
    parser.add_argument(
        "--purpose", choices=list(plan.Purpose), help="required for full fleet gates"
    )
    parser.add_argument("--decides", help="with --purpose merge: what this gate decides")
    parser.add_argument(
        "--on",
        choices=plan.LANES,
        default="this-pc",
        help="the lane: " + "; ".join(f"{name}: {lane.where}" for name, lane in plan.LANES.items()),
    )
    parser.add_argument(
        "--deadline",
        type=positive_integer,
        default=DEFAULT_DEADLINE_MINUTES,
        metavar="MINUTES",
        help="how long to wait for the fleet job, queue time included (default %(default)s)",
    )
    # The step of a fleet job fleet.job builds: its unit is in the environment, not in options.
    parser.add_argument("--fleet-job", action="store_true", help=argparse.SUPPRESS)
    return parser


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    arguments = parser().parse_args(argv)
    if arguments.plan or arguments.raise_to or arguments.reason:
        return change_plan(arguments)
    if arguments.fleet_job:
        # Decided where it was submitted: the job runs its unit, deciding nothing (GR-1). Its
        # verdict stays inside the log the waiting side reads.
        with fleet.logged_to_job_results():
            return verdict(lambda: local_gate(plan.GateUnit.from_environment(), fleet_job=True))
    return verdict(lambda: routed(arguments))


def verdict(gate: Callable[[], int]) -> int:
    try:
        return gate()
    except GateError as error:
        print(f"\nGATE FAILED: {error}", file=sys.stderr)
        return 1


def routed(arguments: argparse.Namespace) -> int:
    """Plan the unit once, in this checkout, refused before anything is queued or claimed; then
    run it as a fleet job or, without the fleet, here. HEAD and the integration commit are read
    once: the commit classified is the one gated (Sol r1, 31 Oct 2026)."""
    request = requested(arguments)
    tip = head(short=False)
    integration = levels.resolved(ROOT, levels.INTEGRATION_REF)
    # On the fleet or, without one, here: a merge gate's tip is what the push fast-forwards to.
    if request.purpose is plan.Purpose.MERGE and not contains(tip, integration):
        message = f"merge {levels.INTEGRATION_REF} first: a merge gate's tip must contain it"
        raise GateError(message)
    # Without an integration commit there is no change to classify: the scoped stages run.
    found = None if integration is None else levels.classified(ROOT, tip, integration)
    unit = plan.unit_for(request, tip, found)
    if arguments.local:
        return local_gate(unit, fleet_job=False, dry_run=arguments.dry_run)
    if (cli := fleet.fleet_cli()) is None:
        print(f"No fleet CLI ({fleet.CLI_VARIABLE}, or `fleet` on PATH): the gate runs on this PC.")
        return local_gate(unit, fleet_job=False, dry_run=arguments.dry_run)
    unit = replace(unit, revision=gated_commit(unit.purpose, tip, integration))
    spec = fleet.job(unit, ROOT)
    if arguments.dry_run:
        print(f"Fleet job ({unit.lane}):\n{fleet.job_text(spec)}")
        return 0
    code = fleet.run_on_fleet(cli, plan.LANES[unit.lane].where, spec, arguments.deadline)
    if code is None:
        # Said aloud to run here instead: the same unit, at the same commit.
        print("The fleet's coordinator can't be reached: the gate runs on this PC.")
        return local_gate(unit, fleet_job=False)
    return code


def requested(arguments: argparse.Namespace) -> plan.Request:
    """The options as a typed request; combinations no run can honour are refused here, the
    purpose first, then what the lane can't run (plan.Request)."""
    purpose = None if arguments.purpose is None else plan.Purpose(arguments.purpose)
    if arguments.plan or arguments.local or not plan.LANES[arguments.on].whole:
        if purpose or arguments.decides is not None:
            message = "--purpose and --decides apply only to full fleet gates."
            raise GateError(message)
    elif not purpose or (purpose is plan.Purpose.MERGE and not (arguments.decides or "").strip()):
        message = "full fleet gates require --purpose build or --purpose merge --decides TEXT."
        raise GateError(message)
    elif arguments.decides is not None and purpose is not plan.Purpose.MERGE:
        message = "--decides requires --purpose merge."
        raise GateError(message)
    return plan.Request(
        lane=arguments.on,
        purpose=purpose,
        decides=arguments.decides,
        tests=tuple(arguments.tests or ()),
        only_mongo=arguments.only_mongo,
        workers=arguments.workers,
        clean=arguments.clean,
    )


def change_plan(arguments: argparse.Namespace) -> int:
    """`--plan`: HEAD's change level and what it asks, computed in this checkout."""
    try:
        print(levels.plan_text(planned(arguments)))
    except GateError as error:
        print(f"\nPLAN FAILED: {error}", file=sys.stderr)
        return 1
    return 0


def planned(arguments: argparse.Namespace) -> levels.Classification:
    if not arguments.plan or (arguments.reason and not arguments.raise_to):
        message = "--raise and --reason go with --plan, and --reason only with --raise."
        raise GateError(message)
    requested(arguments)
    if (found := levels.classified()) is None:
        message = f"no {levels.INTEGRATION_REF} to compare HEAD with: `git fetch origin`."
        raise GateError(message)
    if arguments.raise_to:
        return levels.raised(found, levels.Level[arguments.raise_to], arguments.reason or "")
    return found


def contains(tip: str, integration: str | None) -> bool:
    """Whether `tip` holds the integration commit; without one, it can't."""
    if integration is None:
        return False
    ancestor = capture([tool("git"), "merge-base", "--is-ancestor", integration, tip], cwd=ROOT)
    if ancestor.returncode not in (0, 1):
        raise GateError(ancestor.stderr)
    return ancestor.returncode == 0


def gated_commit(purpose: plan.Purpose | None, tip: str, integration: str | None) -> str:
    """The fleet input: `tip` for a merge gate, which was refused unless it holds the
    integration commit, and for a tip that holds it; else `tip` merged onto it, as a pull
    request's merge ref. Both parents are the ones resolved once by the caller, so a fetch
    since can't swap in another commit (r4 R4-1)."""
    if integration is None:
        message = f"no {levels.INTEGRATION_REF} to merge HEAD onto: `git fetch origin`."
        raise GateError(message)
    if purpose is plan.Purpose.MERGE or contains(tip, integration):
        print(f"Gating HEAD {tip[:8]}.")
        return tip
    git = tool("git")
    merged = capture([git, "merge-tree", "--write-tree", integration, tip], cwd=ROOT)
    if merged.returncode != 0:
        message = (
            f"cannot merge {levels.INTEGRATION_REF} for the gate:\n{merged.stdout}{merged.stderr}"
        )
        raise GateError(message)
    tree = merged.stdout.split("\n", 1)[0]
    message = f"gate: {tip[:8]} merged onto {levels.INTEGRATION_REF} {integration[:8]}"
    parents = ["-p", tip, "-p", integration]
    commit = run([git, "commit-tree", tree, *parents, "-m", message], ROOT, quiet=True).strip()
    print(f"Gating {commit[:8]}: {message.removeprefix('gate: ')}.")
    return commit
