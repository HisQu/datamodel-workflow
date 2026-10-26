# ruff: noqa: T201, S603, PLR0917
"""Gate command line and execution plan."""

from __future__ import annotations

import argparse
import contextlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pinned_versions

from .common import (
    CHECK_RECIPE,
    CPU_LIMIT,
    EXCHANGE_TEST,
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


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(
        description=(
            "The gate before a push: `just check` on a clean snapshot of HEAD, "
            "with every database and\n"
            "required exchange test run once, with explicit opt-in exclusions."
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
        default=default_workers(),
        help="pytest-xdist workers for the server tests (default: half the CPUs, %(default)s)",
    )
    arguments = parser.parse_args(argv)
    try:
        with claimed_snapshot(ROOT / LOCAL_FOLDER) as snapshot:
            return gate(arguments, snapshot, GateRun.new())
    except GateError as error:
        print(f"\nGATE FAILED: {error}", file=sys.stderr)
        return 1


def gate(arguments: argparse.Namespace, snapshot: Path, gate_run: GateRun) -> int:
    git, docker = tool("git"), tool("docker")
    head = run([git, "rev-parse", "--short", "HEAD"], ROOT, quiet=True).strip()
    versions = pinned_versions.parse(git_show(ROOT, pinned_versions.VERSIONS_FILE))
    mongo_image = versions.images["mongo"].reference
    exchange = Exchange.read(git_show(ROOT, "compose.exchange.yml"))
    nrese_image = nrese_image_tag()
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
        f"--numprocesses={arguments.workers}",
        "--dist=loadgroup",
        "--override-ini=console_output_style=count",
    ]
    pytest += arguments.tests or []
    exclusions = [*OPT_IN_EXCLUSIONS]
    if stale := [path for path in exclusions if not (ROOT / "server" / path).is_file()]:
        raise GateError("opt-in exclusions name missing test files: " + ", ".join(stale))
    if arguments.only_mongo:
        exclusions.append(EXCHANGE_TEST)
    pytest += [f"--ignore={name}" for name in exclusions]
    print("Gate plan:")
    for number, step in enumerate(
        plan(arguments, head, snapshot, gate_run, mongo_image, nrese_image, pytest), start=1
    ):
        print(f"  {number}. {step}")
    if arguments.dry_run:
        return 0
    if not arguments.only_mongo:
        run([docker, "image", "inspect", nrese_image, "--format", "{{.Id}}"], ROOT, quiet=True)
    archive = subprocess.Popen(
        [git, "archive", "--format=tar", "HEAD"], cwd=ROOT, stdout=subprocess.PIPE
    )
    refresh_snapshot(snapshot, snapshot.with_name(f"{snapshot.name}-kept"), archive)
    (snapshot / ".gate-head").write_text(head, encoding="utf-8")
    # The snapshot is no git work tree: checks that list tracked files read this list instead.
    listing = [git, "ls-tree", "-r", "-z", "--name-only", "HEAD"]
    tracked = subprocess.run(listing, cwd=ROOT, capture_output=True, check=True).stdout
    (snapshot / TRACKED_FILES).write_bytes(tracked)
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
    print(
        f"\nGATE PASSED at {head} ({gate_run.run_id}): required outcomes passed. "
        f"Excluded: {', '.join(exclusions)}."
    )
    return 0


def plan(  # noqa: PLR0913
    arguments: argparse.Namespace,
    head: str,
    snapshot: Path,
    gate_run: GateRun,
    mongo_image: str,
    nrese_image: str,
    pytest: list[str],
) -> list[str]:
    where = snapshot.relative_to(ROOT).as_posix()
    steps = [f"snapshot of HEAD {head} in {where} (installed packages kept)"]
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
    steps.extend(f"exclude {name}: {reason}" for name, reason in OPT_IN_EXCLUSIONS.items())
    if arguments.only_mongo:
        steps.append(f"exclude {EXCHANGE_TEST}: --only-mongo leaves the exchange stack out")
    labels = ", ".join(f"{key}={value}" for key, value in gate_run.labels.items())
    steps.append(f"label every container, volume and network with {labels}")
    steps.append(f"on every exit, remove exactly what carries {gate_run.run_id}")
    return steps
