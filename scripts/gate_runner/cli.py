# ruff: noqa: T201, S603, PLR0917
"""Gate command line and execution plan."""

from __future__ import annotations

import argparse
import contextlib
import copy
import os
import socket
import subprocess
import sys
import tempfile
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import mongo_search
import pinned_versions

from . import fleet, gta_input, packaged_install
from .common import (
    CHECK_RECIPE,
    EXCHANGE_TEST,
    LOCAL_FOLDER,
    OPT_IN_EXCLUSIONS,
    OUTCOME_REPORT,
    ROOT,
    RUN_LABEL,
    STARTED_LABEL,
    TEST_TIMEOUT_SECONDS,
    TRACKED_FILES,
    VISIBLE_IDS_RECIPE,
    GateError,
    capture,
    run,
    tool,
)
from .containers import TEST_STACK, Exchange, test_against_databases
from .outcomes import forbidden_outcomes
from .phases import PhaseLog, Scope
from .runs import GateRun, remove_run
from .snapshot import claimed_snapshot, install_node_packages, refresh_snapshot, remove_tree
from .static_checks import WORKERS_BESIDE_TESTS, run_static_checks, static_checks_beside
from .watch import SAMPLE_SECONDS

if TYPE_CHECKING:
    from collections.abc import Callable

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


def head(*, short: bool) -> str:
    argv = [tool("git"), "rev-parse", *(["--short"] if short else []), "HEAD"]
    return run(argv, ROOT, quiet=True).strip()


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


def local_gate(arguments: argparse.Namespace) -> int:
    # The snapshot owns its environments: a host's no-sync flag (set while servers run from the
    # checkout) must not reach the snapshot's uv. The gate runs uv nowhere else.
    os.environ.pop("UV_NO_SYNC", None)
    if arguments.gta_from_fleet_input:
        gta_input.serve_from_checkout(ROOT, ROOT.parent)
    snapshots = fleet.HOST_SNAPSHOTS.expanduser() if arguments.fleet_job else ROOT / LOCAL_FOLDER
    with claimed_snapshot(snapshots) as snapshot:
        # A fleet job's results go back to whoever waits; here, beside the snapshot slot.
        fleet_out = os.environ.get("FLEET_OUT")
        results = Path(fleet_out) if arguments.fleet_job and fleet_out else None
        if results is None:
            results = snapshots / f"{snapshot.name}.results"
            remove_tree(results)
        return gate(arguments, snapshot, results, GateRun.new())


def nrese_built(docker: str, image: str) -> bool:
    return capture([docker, "image", "inspect", image, "--format", "{{.Id}}"]).returncode == 0


def gate(arguments: argparse.Namespace, snapshot: Path, results: Path, gate_run: GateRun) -> int:
    commit = head(short=True)
    if arguments.static_only:
        steps = [f"just {CHECK_RECIPE} on the snapshot, including database-free server tests"]
        verdict = f"database-free checks and server tests (just {CHECK_RECIPE})"
        phases = PhaseLog(gate_run.run_id, commit, Scope.STATIC_ONLY)
        return run_in_snapshot(
            arguments,
            snapshot,
            results,
            phases,
            steps,
            verdict,
            partial(
                run_static_checks,
                environment={
                    **os.environ,
                    "CHECK_WORKERS": str(arguments.workers or default_workers()),
                },
            ),
            node=True,
            gate_run=gate_run,
        )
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
    with_exchange = EXCHANGE_TEST not in exclusions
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
        f"--override-ini=faulthandler_timeout={TEST_TIMEOUT_SECONDS}",
        "--override-ini=faulthandler_exit_on_timeout=true",
    ]
    pytest += arguments.tests or []
    pytest += [f"--ignore={name}" for name in exclusions]
    steps = plan(
        arguments,
        gate_run,
        mongo_image,
        versions.images["mongot"].reference,
        nrese_image,
        pytest,
        exclusions,
        with_exchange=with_exchange,
    )

    def server_tests(checkout: Path, phases: PhaseLog) -> None:
        try:
            with (
                contextlib.nullcontext()
                if arguments.tests
                else static_checks_beside(checkout, phases)
            ):
                test_against_databases(
                    checkout,
                    pytest,
                    exchange,
                    nrese_image,
                    gate_run,
                    phases,
                    with_exchange=with_exchange,
                )
            skipped = forbidden_outcomes(checkout / "server" / OUTCOME_REPORT)
            if skipped:
                message = "required tests skipped or xfailed:\n  " + "\n  ".join(skipped)
                raise GateError(message)
            if not arguments.tests:
                visible_ids(checkout, docker, gate_run, phases)
        finally:
            remove_tree(temporary)

    excluded = [
        f"{name} ({reason})" if name == EXCHANGE_TEST else name
        for name, reason in exclusions.items()
    ]
    verdict = f"required outcomes passed. Excluded: {', '.join(excluded)}"
    scope = (
        Scope.SELECTED_SERVER
        if arguments.tests
        else Scope.FULL
        if with_exchange
        else Scope.WITHOUT_EXCHANGE
    )
    phases = PhaseLog(gate_run.run_id, commit, scope)
    # The static checks beside the tests need the Node packages; named tests alone don't.
    return run_in_snapshot(
        arguments,
        snapshot,
        results,
        phases,
        steps,
        verdict,
        server_tests,
        node=not arguments.tests,
        gate_run=gate_run,
    )


def visible_ids(checkout: Path, docker: str, gate_run: GateRun, phases: PhaseLog) -> None:
    """P-I's check as a phase of its own, after the server tests' stack is gone: it starts a
    MongoDB of its own. That stack carries the run's labels, and whatever of it is left on any
    exit, an interrupt that ends its launcher at once included, goes like the run's others."""
    labels = f"{RUN_LABEL}={gate_run.run_id} {STARTED_LABEL}={gate_run.started}"
    failure: BaseException | None = None
    try:
        with phases.phase(VISIBLE_IDS_RECIPE) as phase:
            command = [tool("just"), f"stack_labels={labels}", VISIBLE_IDS_RECIPE]
            run(command, checkout, phase=phase)
    except BaseException as error:
        failure = error
        raise
    finally:
        if cleanup_errors := remove_run(docker, gate_run.run_id):
            message = "cleanup failed: " + "; ".join(cleanup_errors)
            if failure is not None:
                message = f"{failure}; {message}"
            raise GateError(message) from failure


def run_in_snapshot(  # noqa: PLR0913
    arguments: argparse.Namespace,
    snapshot: Path,
    results: Path,
    phases: PhaseLog,
    steps: list[str],
    verdict: str,
    body: Callable[[Path, PhaseLog], None],
    *,
    node: bool,
    gate_run: GateRun,
) -> int:
    """Print the plan; unless a dry run, run the body in a fresh snapshot of HEAD with the
    server's packages installed (and the Node packages when `node`), write its phases to
    `results`, then print the summary line, which names the run's scope."""
    where = snapshot.relative_to(ROOT).as_posix() if snapshot.is_relative_to(ROOT) else snapshot
    print("Gate plan:")
    plan_steps = [f"snapshot of HEAD {phases.commit} in {where} (installed packages kept)"]
    plan_steps += steps
    if arguments.static_only:
        plan_steps.append(
            f"SKIP {packaged_install.RECIPE}: --static-only excludes packaged runtime checks"
        )
    elif not arguments.tests:
        plan_steps.append(
            f"{packaged_install.RECIPE}: "
            + (
                "build, install, pair and run a library Python tool"
                if arguments.packaged_install == "run"
                else "SKIP (no connector, packaging, pins or library-tool changes)"
            )
        )
    else:
        plan_steps.append(f"SKIP {packaged_install.RECIPE}: --tests runs only named server tests")
    plan_steps.append(f"phase timings, container samples and the JUnit report into {results}")
    for number, step in enumerate(plan_steps, start=1):
        print(f"  {number}. {step}")
    if arguments.dry_run:
        return 0
    failure: str | None = "interrupted"
    try:
        with phases.phase("snapshot"):
            prepare_snapshot(snapshot, phases.commit)
        with phases.phase("server-environment") as phase:
            run([tool("uv"), "sync", "--directory", "server", "--locked"], snapshot, phase=phase)
        if node:
            with phases.phase("node-packages") as phase:
                install_node_packages(snapshot, phase)
        body(snapshot, phases)
        if not arguments.tests and not arguments.static_only:
            packaged_install.check(
                snapshot, phases, gate_run, selected=arguments.packaged_install == "run"
            )
        failure = None
    except GateError as error:
        failure = str(error)
        raise
    finally:
        try:
            phases.write(results, snapshot / "server" / OUTCOME_REPORT, failure)
        except OSError as error:
            # The record must not hide the gate's own outcome.
            print(f"\nThe phase log could not be written to {results}: {error}", flush=True)
        if arguments.clean:
            remove_tree(snapshot)
    print(f"\nGATE PASSED at {phases.commit} ({phases.run_id}), scope {phases.scope}: {verdict}.")
    return 0


def prepare_snapshot(snapshot: Path, commit: str) -> None:
    """The snapshot holds HEAD's files, its installed packages kept, and the tracked-file list."""
    git = tool("git")
    archive = subprocess.Popen(
        [git, "archive", "--format=tar", "HEAD"], cwd=ROOT, stdout=subprocess.PIPE
    )
    refresh_snapshot(snapshot, snapshot.with_name(f"{snapshot.name}-kept"), archive)
    (snapshot / ".gate-head").write_text(commit, encoding="utf-8")
    # The snapshot is no git work tree: checks that list tracked files read this list instead.
    listing = [git, "ls-tree", "-r", "-z", "--name-only", "HEAD"]
    tracked = subprocess.run(listing, cwd=ROOT, capture_output=True, check=True).stdout
    (snapshot / TRACKED_FILES).write_bytes(tracked)


def plan(  # noqa: PLR0913
    arguments: argparse.Namespace,
    gate_run: GateRun,
    mongo_image: str,
    mongot_image: str,
    nrese_image: str,
    pytest: list[str],
    exclusions: dict[str, str],
    *,
    with_exchange: bool,
) -> list[str]:
    """The steps after the snapshot."""
    steps = (
        []
        if arguments.tests
        else [f"just {CHECK_RECIPE}, beside the server tests, CHECK_WORKERS={WORKERS_BESIDE_TESTS}"]
    )
    stack = gate_run.search_stack
    steps.append(
        f"disposable MongoDB {mongo_image} as {stack.mongo} on a port Docker picks, a "
        f"single-node replica set, with mongot {mongot_image} as {stack.mongot} beside it on "
        f"network {stack.network} (MongoDB Search); data and index in memory "
        f"(mongod {TEST_STACK.mongod_memory} with a {mongo_search.IN_MEMORY_OPLOG[1]} MB oplog, "
        f"mongot {TEST_STACK.mongot_memory}; {TEST_STACK.cpus} cpus each)"
    )
    if with_exchange:
        steps.append(
            f"exchange stack as project {gate_run.exchange_project}: QLever and NRESE "
            f"({nrese_image}) on free loopback ports"
        )
    steps.append("uv " + " ".join(pytest[1:]))
    steps.append(
        f"sample mongod's memory and counters every {SAMPLE_SECONDS} s; stop the tests at once "
        "if the MongoDB stack dies or Docker kills a container for memory"
    )
    steps.append("fail on a skip or xfail of any mongo_integration or exchange test")
    if not arguments.tests:
        steps.append(
            f"then just {VISIBLE_IDS_RECIPE}: the main pages headless on a fictional world, its "
            "own disposable MongoDB and the pinned browser; fail on a raw ID beyond its baseline"
        )
    steps.extend(f"exclude {name}: {reason}" for name, reason in exclusions.items())
    labels = ", ".join(f"{key}={value}" for key, value in gate_run.labels.items())
    steps.append(f"label every container, volume and network with {labels}")
    steps.append(f"on every exit, remove exactly what carries {gate_run.run_id}")
    return steps
