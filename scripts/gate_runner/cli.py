# ruff: noqa: T201
"""Gate command line: the options, and the routing to a fleet job or this host."""

from __future__ import annotations

import argparse
import contextlib
import copy
import sys

import mongo_search

from . import fleet, levels
from .common import ROOT, GateError, capture, default_workers, head, run, tool
from .local_run import local_gate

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
    parser.add_argument("--local", action="store_true", help="run on this PC, not as a fleet job")
    parser.add_argument(
        "--purpose", choices=("build", "merge"), help="required for full fleet gates"
    )
    parser.add_argument("--decides", help="with --purpose merge: what this gate decides")
    parser.add_argument(
        "--on",
        choices=fleet.TARGETS,
        default="this-pc",
        help="the fleet target: "
        + "; ".join(f"{name}: {target.where}" for name, target in fleet.TARGETS.items()),
    )
    parser.add_argument(
        "--deadline",
        type=positive_integer,
        default=DEFAULT_DEADLINE_MINUTES,
        metavar="MINUTES",
        help="how long to wait for the fleet job, queue time included (default %(default)s)",
    )
    # Set by the fleet job a target builds, not by hand.
    parser.add_argument("--fleet-job", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--static-only", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--gta-from-fleet-input", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--packaged-install", choices=("run", "skip"), help=argparse.SUPPRESS)
    parser.add_argument("--check-tray", choices=("run", "skip"), help=argparse.SUPPRESS)
    # The MongoDB stack's profile (scripts/mongo_search.py): smaller for named tests alone.
    parser.add_argument(
        "--stack-profile",
        choices=mongo_search.PROFILES,
        default="full-suite",
        help=argparse.SUPPRESS,
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    arguments = parser().parse_args(argv)
    if arguments.plan or arguments.raise_to or arguments.reason:
        return change_plan(arguments)
    if arguments.packaged_install is None:
        arguments.packaged_install = "run" if levels.packaged_in_full_gate() else "skip"
    if arguments.check_tray is None:
        arguments.check_tray = "run" if levels.tray_in_full_gate() else "skip"
    with fleet.logged_to_job_results() if arguments.fleet_job else contextlib.nullcontext():
        try:
            on_fleet = not (arguments.local or arguments.fleet_job)
            # Every run passes here, a fleet job's own included: refused before anything is
            # queued or claimed, with the options the run would have.
            refuse_unrunnable_options(with_target_options(arguments) if on_fleet else arguments)
            if on_fleet:
                if (code := fleet_gate(arguments)) is not None:
                    return code
                # Said aloud to run here instead: the target's own options still apply.
                arguments = with_target_options(arguments)
            return local_gate(arguments)
        except GateError as error:
            print(f"\nGATE FAILED: {error}", file=sys.stderr)
            return 1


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
    refuse_unrunnable_options(arguments)
    if (found := levels.classified()) is None:
        message = f"no {levels.INTEGRATION_REF} to compare HEAD with: `git fetch origin`."
        raise GateError(message)
    if arguments.raise_to:
        return levels.raised(found, levels.Level[arguments.raise_to], arguments.reason or "")
    return found


def with_target_options(arguments: argparse.Namespace) -> argparse.Namespace:
    """The arguments with the fleet target's own gate options added, as its job runs them."""
    options = list(fleet.TARGETS[arguments.on].gate_options)
    return parser().parse_args(options, namespace=copy.copy(arguments))


def refuse_unrunnable_options(arguments: argparse.Namespace) -> None:
    """Refuse options this run cannot honour, before fleet access or local work."""
    # The host that would build the tray: this one for a local run or a fleet job, else the target.
    host = "this-pc" if arguments.local or arguments.fleet_job else arguments.on
    if (
        arguments.check_tray == "run"
        and not (arguments.static_only or arguments.tests)
        and fleet.TARGETS[host].linux
    ):
        message = "the tray stage builds the Windows tray: run this gate on Windows (--on this-pc)."
        raise GateError(message)
    if (
        arguments.plan
        or arguments.local
        or arguments.fleet_job
        or not fleet.TARGETS[arguments.on].merge_kind
    ):
        if arguments.purpose or arguments.decides is not None:
            message = "--purpose and --decides apply only to full fleet gates."
            raise GateError(message)
    elif not arguments.purpose or (
        arguments.purpose == "merge" and not (arguments.decides or "").strip()
    ):
        message = "full fleet gates require --purpose build or --purpose merge --decides TEXT."
        raise GateError(message)
    elif arguments.decides is not None and arguments.purpose != "merge":
        message = "--decides requires --purpose merge."
        raise GateError(message)
    # On the fleet or, without one, here: a merge gate's tip is what the push fast-forwards to.
    if arguments.purpose == "merge" and integration_behind(head(short=False)) is not None:
        message = f"merge {levels.INTEGRATION_REF} first: a merge gate's tip must contain it"
        raise GateError(message)
    if arguments.static_only and arguments.tests:
        runners = " or ".join(
            f"--on {name}" for name, target in fleet.TARGETS.items() if target.focused
        )
        message = (
            "--tests names server tests, and this gate runs only the database-free checks "
            f"(--static-only, as --on linux does). Run them with {runners} --tests PATH ..."
        )
        raise GateError(message)


def integration_behind(tip: str) -> str | None:
    """Integration's commit when `tip` doesn't contain it; None when it does."""
    git = tool("git")
    base = run([git, "rev-parse", levels.INTEGRATION_REF], ROOT, quiet=True).strip()
    ancestor = capture([git, "merge-base", "--is-ancestor", base, tip], cwd=ROOT)
    if ancestor.returncode not in (0, 1):
        raise GateError(ancestor.stderr)
    return base if ancestor.returncode == 1 else None


def gated_commit(purpose: str | None) -> str:
    """The fleet input: HEAD for a merge gate, whose preflight refused a HEAD lacking integration,
    so a fetch since can't swap in another commit (r4 R4-1), and for a HEAD that contains
    integration; else HEAD merged onto integration."""
    git, tip = tool("git"), head(short=False)
    # Resolve both parents once: a concurrent fetch must not change the tree's parents.
    base = None if purpose == "merge" else integration_behind(tip)
    if base is None:
        print(f"Gating HEAD {tip[:8]}.")
        return tip
    merged = capture([git, "merge-tree", "--write-tree", base, tip], cwd=ROOT)
    if merged.returncode != 0:
        message = (
            f"cannot merge {levels.INTEGRATION_REF} for the gate:\n{merged.stdout}{merged.stderr}"
        )
        raise GateError(message)
    tree = merged.stdout.split("\n", 1)[0]
    message = f"gate: {tip[:8]} merged onto {levels.INTEGRATION_REF} {base[:8]}"
    parents = ["-p", tip, "-p", base]
    commit = run([git, "commit-tree", tree, *parents, "-m", message], ROOT, quiet=True).strip()
    print(f"Gating {commit[:8]}: {message.removeprefix('gate: ')}.")
    return commit


def fleet_gate(arguments: argparse.Namespace) -> int | None:
    """The gate as a fleet job; None, said aloud, when it runs here instead."""
    if fleet.TARGETS[arguments.on].focused and not arguments.tests:
        message = f"--on {arguments.on} runs the server tests you name: add --tests PATH ..."
        raise GateError(message)
    if (cli := fleet.fleet_cli()) is None:
        print(f"No fleet CLI ({fleet.CLI_VARIABLE}, or `fleet` on PATH): the gate runs on this PC.")
        return None
    spec = fleet.job(
        arguments.on,
        gated_commit(arguments.purpose),
        ROOT,
        forwarded(arguments),
        arguments.workers,
        purpose=arguments.purpose,
        decides=arguments.decides,
    )
    if arguments.dry_run:
        print(f"Fleet job ({arguments.on}):\n{fleet.job_text(spec)}")
        return 0
    code = fleet.run_on_fleet(cli, arguments.on, spec, arguments.deadline)
    if code is None:
        print("The fleet's coordinator can't be reached: the gate runs on this PC.")
    return code


def forwarded(arguments: argparse.Namespace) -> list[str]:
    """The options the fleet job's gate repeats (the job sets --workers itself)."""
    argv = ["--packaged-install", arguments.packaged_install]
    argv += ["--check-tray", arguments.check_tray]
    if arguments.only_mongo:
        argv.append("--only-mongo")
    if arguments.clean:
        argv.append("--clean")
    if arguments.tests:
        argv += ["--tests", *arguments.tests]
    return argv
