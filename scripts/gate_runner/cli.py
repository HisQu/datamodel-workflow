# ruff: noqa: T201, S603, PLR0917
"""Gate command line and execution plan."""

from __future__ import annotations

import argparse
import contextlib
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import pinned_versions

from . import fleet
from .common import (
    CHECK_RECIPE,
    CPU_LIMIT,
    EXCHANGE_TEST,
    FLEET_SNAPSHOTS,
    LOCAL_FOLDER,
    MEMORY_LIMIT,
    OPT_IN_EXCLUSIONS,
    OUTCOME_REPORT,
    ROOT,
    TRACKED_FILES,
    GateError,
    run,
    tool,
)
from .containers import Exchange, test_against_databases
from .outcomes import forbidden_outcomes
from .runs import GateRun
from .snapshot import claimed_snapshot, install_node_packages, refresh_snapshot, remove_tree
from .static_checks import static_checks_beside

DEFAULT_DEADLINE_MINUTES = 180


def default_workers() -> int:
    """Half the CPUs this process may use: the rest serve MongoDB and whoever else is here."""
    return max(1, (os.process_cpu_count() or 2) // 2)


def positive_integer(text: str) -> int:
    value = int(text)
    if value < 1:
        message = f"{value} is not a positive number"
        raise argparse.ArgumentTypeError(message)
    return value


def git_show(repository: Path, name: str) -> str:
    return run([tool("git"), "show", f"HEAD:{name}"], repository, quiet=True)


def nrese_image_tag() -> str:
    """The local NRESE image tag, as the justfile derives it from the OWL-RS commit."""
    argv = [tool("just"), "--justfile", str(ROOT / "justfile"), "--evaluate", "nrese_image"]
    return run(argv, ROOT, quiet=True).strip()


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
    return parser


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    arguments = parser().parse_args(argv)
    with fleet.logged_to_job_results() if arguments.fleet_job else contextlib.nullcontext():
        try:
            if not (arguments.local or arguments.fleet_job) and (cli := reachable_fleet()):
                spec = fleet.job(arguments.on, head_commit(), ROOT, forwarded(arguments))
                if not arguments.dry_run:
                    return fleet.run_on_fleet(cli, arguments.on, spec, arguments.deadline)
                print(f"Fleet job ({arguments.on}):\n{fleet.job_text(spec)}\n")
            snapshots = FLEET_SNAPSHOTS.expanduser() if arguments.fleet_job else ROOT / LOCAL_FOLDER
            with claimed_snapshot(snapshots) as snapshot:
                return gate(arguments, snapshot, GateRun.new())
        except GateError as error:
            print(f"\nGATE FAILED: {error}", file=sys.stderr)
            return 1


def reachable_fleet() -> str | None:
    """The fleet CLI when its coordinator answers; else None, said aloud: the gate runs here."""
    cli = fleet.fleet_cli()
    if cli is None:
        print(f"No fleet CLI ({fleet.CLI_VARIABLE}, or `fleet` on PATH): the gate runs on this PC.")
    elif not fleet.coordinator_reachable(cli):
        print("The fleet's coordinator can't be reached: the gate runs on this PC.")
        return None
    return cli


def head_commit() -> str:
    return run([tool("git"), "rev-parse", "HEAD"], ROOT, quiet=True).strip()


def forwarded(arguments: argparse.Namespace) -> list[str]:
    """The options the fleet job's gate repeats."""
    options = [flag for flag in ("only_mongo", "clean") if getattr(arguments, flag)]
    argv = ["--" + flag.replace("_", "-") for flag in options]
    if arguments.workers:
        argv += ["--workers", str(arguments.workers)]
    if arguments.tests:
        argv += ["--tests", *arguments.tests]
    return argv


def nrese_built(docker: str, image: str) -> bool:
    inspect = [docker, "image", "inspect", image, "--format", "{{.Id}}"]
    return (
        subprocess.run(
            inspect, capture_output=True, stdin=subprocess.DEVNULL, check=False
        ).returncode
        == 0
    )


def gate(arguments: argparse.Namespace, snapshot: Path, gate_run: GateRun) -> int:
    git = tool("git")
    head = run([git, "rev-parse", "--short", "HEAD"], ROOT, quiet=True).strip()
    if arguments.static_only:
        return static_gate(arguments, snapshot, gate_run, head)
    docker = tool("docker")
    versions = pinned_versions.parse(git_show(ROOT, pinned_versions.VERSIONS_FILE))
    mongo_image = versions.images["mongo"].reference
    exchange = Exchange.read(git_show(ROOT, "compose.exchange.yml"))
    nrese_image = nrese_image_tag()
    exclusions = dict(OPT_IN_EXCLUSIONS)
    if stale := [path for path in exclusions if not (ROOT / "server" / path).is_file()]:
        raise GateError("opt-in exclusions name missing test files: " + ", ".join(stale))
    if arguments.only_mongo:
        exclusions[EXCHANGE_TEST] = "--only-mongo leaves the exchange stack out"
    elif not arguments.dry_run and not nrese_built(docker, nrese_image):
        host = os.environ.get("FLEET_HOST") or socket.gethostname()
        if not arguments.exchange_if_built:
            message = (
                f"the NRESE image {nrese_image} is not on {host}: "
                "`just nrese-build` once, or --only-mongo."
            )
            raise GateError(message)
        # NRESE is deferred: a host without its image runs the rest and names what it left out.
        exclusions[EXCHANGE_TEST] = f"host constraint: no NRESE image {nrese_image} on {host}"
        arguments.only_mongo = True
    # The run's own short temporary root. Under pytest's default root and a worker folder, a
    # test's repository ref passed MAX_PATH, which libgit2 cannot read on Windows.
    temporary = Path(tempfile.gettempdir()) / gate_run.run_id
    pytest = [
        tool("uv"),
        "run",
        "--no-sync",
        "--directory",
        "server",
        "pytest",
        "-q",
        "-rsx",
        "-p",
        "gate",
        f"--junitxml={OUTCOME_REPORT}",
        "-p",
        "no:cacheprovider",
        f"--basetemp={temporary}",
        # Tests marked with one xdist_group share a worker: a stack they restart, a seed.
        f"--numprocesses={arguments.workers or default_workers()}",
        "--dist=loadgroup",
        "--override-ini=console_output_style=count",
    ]
    pytest += arguments.tests or []
    pytest += [f"--ignore={name}" for name in exclusions]
    print("Gate plan:")
    for number, step in enumerate(
        plan(arguments, head, snapshot, gate_run, mongo_image, nrese_image, pytest, exclusions),
        start=1,
    ):
        print(f"  {number}. {step}")
    if arguments.dry_run:
        return 0
    prepare_snapshot(snapshot, head)
    try:
        run([tool("uv"), "sync", "--directory", "server", "--locked"], snapshot)
        if not arguments.tests:
            install_node_packages(snapshot)
        with contextlib.nullcontext() if arguments.tests else static_checks_beside(snapshot):
            test_against_databases(
                arguments, snapshot, pytest, exchange, mongo_image, nrese_image, gate_run
            )
        skipped = forbidden_outcomes(snapshot / "server" / OUTCOME_REPORT)
        if skipped:
            message = "required tests skipped or xfailed:\n  " + "\n  ".join(skipped)
            raise GateError(message)
    finally:
        remove_tree(temporary)
        if arguments.clean:
            remove_tree(snapshot)
    excluded = list(OPT_IN_EXCLUSIONS)
    if EXCHANGE_TEST in exclusions:
        excluded.append(f"{EXCHANGE_TEST} ({exclusions[EXCHANGE_TEST]})")
    print(
        f"\nGATE PASSED at {head} ({gate_run.run_id}): required outcomes passed. "
        f"Excluded: {', '.join(excluded)}."
    )
    return 0


def static_gate(arguments: argparse.Namespace, snapshot: Path, gate_run: GateRun, head: str) -> int:
    """The database-free part: `just check-except-server-tests` on the snapshot, no Docker."""
    print("Gate plan:")
    print(f"  1. snapshot of HEAD {head} in {display(snapshot)} (installed packages kept)")
    print(f"  2. just {CHECK_RECIPE}; no database, no server tests")
    if arguments.dry_run:
        return 0
    prepare_snapshot(snapshot, head)
    try:
        run([tool("uv"), "sync", "--directory", "server", "--locked"], snapshot)
        install_node_packages(snapshot)
        run([tool("just"), CHECK_RECIPE], snapshot)
    finally:
        if arguments.clean:
            remove_tree(snapshot)
    print(
        f"\nGATE PASSED at {head} ({gate_run.run_id}): database-free checks only "
        f"(just {CHECK_RECIPE}); the server tests did not run here."
    )
    return 0


def prepare_snapshot(snapshot: Path, head: str) -> None:
    """The snapshot holds HEAD's files, its installed packages kept, and the tracked-file list."""
    git = tool("git")
    archive = subprocess.Popen(
        [git, "archive", "--format=tar", "HEAD"], cwd=ROOT, stdout=subprocess.PIPE
    )
    refresh_snapshot(snapshot, snapshot.with_name(f"{snapshot.name}-kept"), archive)
    (snapshot / ".gate-head").write_text(head, encoding="utf-8")
    # The snapshot is no git work tree: checks that list tracked files read this list instead.
    listing = [git, "ls-tree", "-r", "-z", "--name-only", "HEAD"]
    tracked = subprocess.run(listing, cwd=ROOT, capture_output=True, check=True).stdout
    (snapshot / TRACKED_FILES).write_bytes(tracked)


def display(snapshot: Path) -> str:
    return snapshot.relative_to(ROOT).as_posix() if snapshot.is_relative_to(ROOT) else str(snapshot)


def plan(  # noqa: PLR0913
    arguments: argparse.Namespace,
    head: str,
    snapshot: Path,
    gate_run: GateRun,
    mongo_image: str,
    nrese_image: str,
    pytest: list[str],
    exclusions: dict[str, str],
) -> list[str]:
    steps = [f"snapshot of HEAD {head} in {display(snapshot)} (installed packages kept)"]
    if not arguments.tests:
        steps.append(f"just {CHECK_RECIPE}, beside the server tests")
    steps.append(
        f"disposable MongoDB {mongo_image} as {gate_run.mongo_container} on a port Docker "
        f"picks, its data in memory ({MEMORY_LIMIT}, {CPU_LIMIT} cpus)"
    )
    if not arguments.only_mongo:
        steps.append(
            f"exchange stack as project {gate_run.exchange_project}: QLever and NRESE "
            f"({nrese_image}) on free loopback ports"
        )
    steps.append("uv " + " ".join(pytest[1:]))
    steps.append("fail on a skip or xfail of any mongo_integration or exchange test")
    steps.extend(f"exclude {name}: {reason}" for name, reason in exclusions.items())
    labels = ", ".join(f"{key}={value}" for key, value in gate_run.labels.items())
    steps.append(f"label every container, volume and network with {labels}")
    steps.append(f"on every exit, remove exactly what carries {gate_run.run_id}")
    return steps
