# ruff: noqa: T201
"""Gate command line: the options, and the routing to a fleet job or this host."""

from __future__ import annotations

import argparse
import contextlib
import copy
import sys

from . import fleet, packaged_install
from .common import ROOT, GateError, default_workers, head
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
            "when the fleet can't be reached."
        )
    )
    parser.add_argument("--dry-run", action="store_true", help="print the plan, start nothing")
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
    parser.add_argument("--exchange-if-built", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--static-only", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--gta-from-fleet-input", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--packaged-install", choices=("run", "skip"), help=argparse.SUPPRESS)
    return parser


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    arguments = parser().parse_args(argv)
    if arguments.packaged_install is None:
        arguments.packaged_install = "run" if packaged_install.needed() else "skip"
    with fleet.logged_to_job_results() if arguments.fleet_job else contextlib.nullcontext():
        try:
            on_fleet = not (arguments.local or arguments.fleet_job)
            # Every run passes here, a fleet job's own included: refused before anything is
            # queued or claimed, with the options the run would have.
            refuse_unrunnable_tests(with_target_options(arguments) if on_fleet else arguments)
            if on_fleet:
                if (code := fleet_gate(arguments)) is not None:
                    return code
                # Said aloud to run here instead: the target's own options still apply.
                arguments = with_target_options(arguments)
            return local_gate(arguments)
        except GateError as error:
            print(f"\nGATE FAILED: {error}", file=sys.stderr)
            return 1


def with_target_options(arguments: argparse.Namespace) -> argparse.Namespace:
    """The arguments with the fleet target's own gate options added, as its job runs them."""
    options = list(fleet.TARGETS[arguments.on].gate_options)
    return parser().parse_args(options, namespace=copy.copy(arguments))


def refuse_unrunnable_tests(arguments: argparse.Namespace) -> None:
    """A database-free gate runs no server tests: named ones are refused, never dropped."""
    if arguments.static_only and arguments.tests:
        runners = " or ".join(
            f"--on {name}" for name, target in fleet.TARGETS.items() if target.focused
        )
        message = (
            "--tests names server tests, and this gate runs only the database-free checks "
            f"(--static-only, as --on linux does). Run them with {runners} --tests PATH ..."
        )
        raise GateError(message)


def fleet_gate(arguments: argparse.Namespace) -> int | None:
    """The gate as a fleet job; None, said aloud, when it runs here instead."""
    if fleet.TARGETS[arguments.on].focused and not arguments.tests:
        message = f"--on {arguments.on} runs the server tests you name: add --tests PATH ..."
        raise GateError(message)
    if (cli := fleet.fleet_cli()) is None:
        print(f"No fleet CLI ({fleet.CLI_VARIABLE}, or `fleet` on PATH): the gate runs on this PC.")
        return None
    spec = fleet.job(arguments.on, head(short=False), ROOT, forwarded(arguments), arguments.workers)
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
    if arguments.only_mongo:
        argv.append("--only-mongo")
    if arguments.clean:
        argv.append("--clean")
    if arguments.tests:
        argv += ["--tests", *arguments.tests]
    return argv
