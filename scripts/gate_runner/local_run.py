# ruff: noqa: T201, S603, PLR0917
"""The gate's run of one unit (plan.py), one lane, on a snapshot of its commit: its steps, its
stages and its summary line. Every file it reads comes from that commit, never from a HEAD that
may have moved since the unit was planned (C3-06)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import docker_labels
import mongo_search
import pinned_versions
from local_setup import REPOSITORY_ROOT, RESEARCHSPACE_TOOL_DIRECTORY

from . import fleet, gta_input, packaged_install
from .common import (
    CHECK_OUTPUTS,
    CHECK_OUTPUTS_RESULT,
    CHECK_RECIPE,
    EXCHANGE_TEST,
    JUST_PACKAGE,
    LOCAL_FOLDER,
    NRESE_BUILD_RECIPE,
    OPT_IN_EXCLUSIONS,
    OUTCOME_REPORT,
    ROOT,
    TEST_TIMEOUT_SECONDS,
    TRACKED_FILES,
    VISIBLE_IDS_RECIPE,
    GateError,
    capture,
    default_workers,
    run,
    tool,
)
from .containers import Exchange, test_against_databases
from .outcomes import RERUN_LIMIT, forbidden_outcomes
from .phases import PhaseLog
from .plan import LANES, GateUnit, Stage
from .runs import GateRun, leftover_runs, remove_run
from .snapshot import claimed_snapshot, install_node_packages, refresh_snapshot, remove_tree
from .stale import DEFAULT_AGE_HOURS, stale_runs
from .static_checks import SERVER_TESTS_RECIPE, check_recipes, leaf_table, run_static_checks
from .watch import SAMPLE_SECONDS

if TYPE_CHECKING:
    from collections.abc import Callable


def git_show(repository: Path, commit: str, name: str) -> str:
    return run([tool("git"), "show", f"{commit}:{name}"], repository, quiet=True)


def tracked_at(commit: str, name: str) -> bool:
    return capture([tool("git"), "cat-file", "-e", f"{commit}:{name}"], cwd=ROOT).returncode == 0


def nrese_image_tag(commit: str) -> str:
    """The NRESE image tag, as the justfile at `commit` derives it from the OWL-RS commit."""
    with tempfile.TemporaryDirectory(prefix="dmw-gate-justfile-") as folder:
        justfile = Path(folder) / "justfile"
        justfile.write_text(git_show(ROOT, commit, "justfile"), encoding="utf-8")
        argv = [tool("just"), "--justfile", str(justfile), "--working-directory", str(ROOT)]
        return run([*argv, "--evaluate", "nrese_image"], ROOT, quiet=True).strip()


def uv_folders(*, fleet_job: bool, platform: str, cache: Path) -> dict[str, str]:
    """What the gate's uv uses on a Windows fleet host: DMW's own Pythons and cache in the host's
    DMW cache, as the Linux lanes' toolchain gives them (install-toolchain.sh env), and no shims
    in the host user's bin. Never the host user's own managed Pythons, whose junctions Windows
    won't let the fleet traverse (os error 448; the fleet-jobs guide, F140). Elsewhere nothing:
    a Linux lane has its toolchain's, a person's own gate keeps that person's uv."""
    if not (fleet_job and platform == "win32"):
        return {}
    return {
        "UV_PYTHON_INSTALL_DIR": str(cache / "python"),
        "UV_CACHE_DIR": str(cache / "uv-cache"),
        "UV_PYTHON_PREFERENCE": "only-managed",
        "UV_PYTHON_INSTALL_BIN": "0",
        # Where the gate's own `just` goes (bring_own_just), the toolchain env's names.
        "UV_TOOL_DIR": str(cache / "uv-tools"),
        "UV_TOOL_BIN_DIR": str(cache / "uv-tools-bin"),
    }


def bring_own_just(tools_bin: Path, version: str) -> None:
    """Installs `just` at `version` (versions.toml) with uv into `uv_folders`' tool folders and
    puts their bin first on PATH: a Windows fleet host need not have one (the orchestrator, 3 Nov
    2026, decision (a)), as the Linux lanes bring theirs. uv replaces it when the pin moves; an
    install that fails fails the gate."""
    run([tool("uv"), "tool", "install", f"{JUST_PACKAGE}=={version}"], ROOT)
    os.environ["PATH"] = os.pathsep.join([str(tools_bin), os.environ.get("PATH", "")])


def local_gate(unit: GateUnit, *, fleet_job: bool, dry_run: bool = False) -> int:
    # The snapshot owns its environments: a host's no-sync flag (set while servers run from the
    # checkout), or an environment it points uv at, must not reach the snapshot's uv, whose
    # projects each keep their own .venv (Sol r2 on slice 3). The gate runs uv nowhere else.
    for variable in ("UV_NO_SYNC", "UV_PROJECT_ENVIRONMENT"):
        os.environ.pop(variable, None)
    cache = fleet.HOST_CACHE.expanduser()
    folders = uv_folders(fleet_job=fleet_job, platform=sys.platform, cache=cache)
    os.environ.update(folders)
    if "UV_TOOL_BIN_DIR" in folders and not dry_run:
        bring_own_just(Path(folders["UV_TOOL_BIN_DIR"]), pinned_versions.load(ROOT).tools["just"])
    # A Windows fleet step is stopped by `taskkill /T /F`, so a cancelled or evicted gate's own
    # cleanup never runs there and nothing sweeps Docker (the fleet owner, until its F66 and F15
    # step 2): a gate starting on Windows removes its earlier runs' leftovers (the orchestrator,
    # 31 Oct 2026, after its dry run on Kraris), each printed first in the gate's log.
    if sys.platform == "win32":
        windows_leftovers(remove=not dry_run)
    if fleet_job and LANES[unit.lane].ships_gta:
        gta_input.serve_from_checkout(ROOT, ROOT.parent)
    snapshots = fleet.HOST_SNAPSHOTS.expanduser() if fleet_job else ROOT / LOCAL_FOLDER
    with claimed_snapshot(snapshots) as snapshot:
        # A fleet job's results go back to whoever waits; here, beside the snapshot slot.
        fleet_out = os.environ.get("FLEET_OUT")
        results = Path(fleet_out) if fleet_job and fleet_out else None
        if results is None:
            results = snapshots / f"{snapshot.name}.results"
            remove_tree(results)
        gate_run = GateRun.new()
        # Whatever the run starts puts the run's labels on what it creates, a test's containers
        # made through product code too (docker_labels.py).
        with docker_labels.exported(gate_run.labels):
            return gate(unit, snapshot, results, gate_run, dry_run=dry_run)


def windows_leftovers(*, remove: bool) -> None:
    """Earlier gate runs' Docker resources, by the gate's run label and older than `just
    gate-clean`'s age (its selection), each named before it goes; with `remove` False (a dry
    run), named only. Nothing without the label is touched, and none of it fails the gate."""
    if (docker := shutil.which("docker")) is None:
        return
    try:
        stale = stale_runs(leftover_runs(docker), DEFAULT_AGE_HOURS)
    except GateError as error:
        print(f"Earlier gate runs' leftovers could not be listed: {error}", flush=True)
        return
    for run_left in stale:
        kinds = ", ".join(f"{kind} {identifier[:12]}" for kind, identifier in run_left.resources)
        verb = "Removing" if remove else "Found (a dry run removes nothing)"
        print(f"{verb} earlier gate run {run_left.run_id}: {kinds}.", flush=True)
        if remove and (errors := remove_run(docker, run_left.run_id)):
            print(f"  not all removed: {'; '.join(errors)}", flush=True)


def nrese_built(docker: str, image: str) -> bool:
    return capture([docker, "image", "inspect", image, "--format", "{{.Id}}"]).returncode == 0


def gate(
    unit: GateUnit, snapshot: Path, results: Path, gate_run: GateRun, *, dry_run: bool = False
) -> int:
    """The unit's lane, alone: the static checks, the packaged install, the visible-ids check,
    the tray, or the server tests against their databases."""
    phases = PhaseLog(gate_run.run_id, unit.revision[:9], unit.scope)
    workers, node = unit.workers or default_workers(), LANES[unit.lane].node
    if Stage.STATIC in unit.stages:
        environment = {**os.environ, "CHECK_WORKERS": str(workers)}
        with_tests = Stage.DB_FREE_TESTS in unit.stages

        def static(checkout: Path, phases: PhaseLog) -> None:
            leaves = check_recipes(checkout)
            if not with_tests:
                # The server lane runs these tests against the databases.
                leaves = [leaf for leaf in leaves if leaf != SERVER_TESTS_RECIPE]
            # Every leaf runs past a failure, so one round names every failing check (PK-2: six
            # fleet rounds for six findings, 31 Oct 2026); a merge gate's too, whose failures
            # are fixed together. The rest cost minutes within this one job.
            try:
                run_static_checks(
                    checkout, phases, environment=environment, keep_going=True, recipes=leaves
                )
            finally:
                print(f"\nThe static checks, leaf by leaf:\n{leaf_table(leaves, phases)}")

        tests = (
            "including"
            if with_tests
            else f"without {SERVER_TESTS_RECIPE}, which the server lane runs:"
        )
        steps = [
            f"just {CHECK_RECIPE} on the snapshot, {tests} database-free server tests; every "
            "leaf runs past a failure, then a table of each leaf's exit code"
        ]
        verdict = f"database-free checks (just {CHECK_RECIPE})"
        return run_in_snapshot(
            unit, snapshot, results, phases, steps, verdict, static, node=node, dry_run=dry_run
        )
    if Stage.PACKAGED in unit.stages:
        steps = [
            f"just {packaged_install.RECIPE}: build, install, pair and run a library Python tool"
        ]
        verdict = "the installed connector paired and ran a library tool"
        body = partial(packaged_install.check, gate_run=gate_run)
        return run_in_snapshot(
            unit, snapshot, results, phases, steps, verdict, body, node=node, dry_run=dry_run
        )
    if Stage.VISIBLE_IDS in unit.stages:
        steps = [
            f"just {VISIBLE_IDS_RECIPE}: the main pages headless on a fictional world, its own "
            "disposable MongoDB and the pinned browser; fail on a raw ID beyond its baseline"
        ]
        verdict = "no raw ID beyond the baseline"

        def pages(checkout: Path, phases: PhaseLog) -> None:
            visible_ids(checkout, tool("docker"), gate_run, phases)

        return run_in_snapshot(
            unit, snapshot, results, phases, steps, verdict, pages, node=node, dry_run=dry_run
        )
    if Stage.TRAY in unit.stages:

        def tray(checkout: Path, phases: PhaseLog) -> None:
            with phases.phase("check-tray") as phase:
                run([tool("just"), "check-tray"], checkout, phase=phase)

        steps = ["just check-tray: the tray's tests and lints, a stand-in connector in its place"]
        return run_in_snapshot(
            unit,
            snapshot,
            results,
            phases,
            steps,
            "the tray's tests and lints passed",
            tray,
            node=node,
            dry_run=dry_run,
        )
    return server_tests(unit, snapshot, results, gate_run, phases, dry_run=dry_run)


def server_tests(  # noqa: PLR0913
    unit: GateUnit,
    snapshot: Path,
    results: Path,
    gate_run: GateRun,
    phases: PhaseLog,
    *,
    dry_run: bool,
) -> int:
    """The server tests the unit names, or all of them, against their databases (and the
    exchange stack when the unit runs it)."""
    commit, workers = unit.revision, unit.workers or default_workers()
    docker = tool("docker")
    versions = pinned_versions.parse(git_show(ROOT, commit, pinned_versions.VERSIONS_FILE))
    mongo_image = versions.images["mongo"].reference
    exchange = Exchange.read(git_show(ROOT, commit, "compose.exchange.yml"))
    nrese_image = nrese_image_tag(commit)
    exclusions = dict(OPT_IN_EXCLUSIONS)
    if stale := [path for path in exclusions if not tracked_at(commit, f"server/{path}")]:
        raise GateError("opt-in exclusions name missing test files: " + ", ".join(stale))
    if Stage.EXCHANGE not in unit.stages:
        exclusions[EXCHANGE_TEST] = "this lane starts no exchange stack"
    with_exchange = EXCHANGE_TEST not in exclusions
    # A host without the pinned NRESE builds it once; its image is that host's cache after.
    build_nrese = with_exchange and not dry_run and not nrese_built(docker, nrese_image)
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
        f"--numprocesses={workers}",
        "--dist=loadgroup",
        "--override-ini=console_output_style=count",
        f"--override-ini=faulthandler_timeout={TEST_TIMEOUT_SECONDS}",
        "--override-ini=faulthandler_exit_on_timeout=true",
    ]
    # The failed tests' one rerun: the same pytest, alone in its process, writing no report.
    run_only = ("--junitxml=", "--numprocesses=", "--dist=")
    rerun = [*(part for part in pytest if not part.startswith(run_only)), "--numprocesses=0"]
    pytest += unit.tests
    # A shard's own ignores (the `rest` shard: the other shards' folders) beside the opt-in
    # exclusions, which no shard runs.
    pytest += [f"--ignore={name}" for name in [*unit.ignores, *exclusions]]
    steps = plan(
        unit,
        gate_run,
        mongo_image,
        versions.images["mongot"].reference,
        nrese_image,
        pytest,
        exclusions,
        with_exchange=with_exchange,
        build_nrese=build_nrese,
    )

    def against_databases(checkout: Path, phases: PhaseLog) -> None:
        try:
            if build_nrese:
                with phases.phase(NRESE_BUILD_RECIPE) as phase:
                    run([tool("just"), NRESE_BUILD_RECIPE], checkout, phase=phase)
            test_against_databases(
                checkout,
                pytest,
                exchange,
                nrese_image,
                gate_run,
                phases,
                rerun=rerun,
                with_exchange=with_exchange,
                profile=mongo_search.PROFILES[LANES[unit.lane].profile],
            )
            skipped = forbidden_outcomes(checkout / "server" / OUTCOME_REPORT)
            if skipped:
                message = "required tests skipped or xfailed:\n  " + "\n  ".join(skipped)
                raise GateError(message)
        finally:
            remove_tree(temporary)

    excluded = [
        f"{name} ({reason})" if name == EXCHANGE_TEST else name
        for name, reason in exclusions.items()
    ]
    verdict = f"required outcomes passed. Excluded: {', '.join(excluded)}"
    return run_in_snapshot(
        unit,
        snapshot,
        results,
        phases,
        steps,
        verdict,
        against_databases,
        node=False,
        dry_run=dry_run,
    )


def visible_ids(checkout: Path, docker: str, gate_run: GateRun, phases: PhaseLog) -> None:
    """P-I's check as a phase of its own, before the server tests' stack starts: it starts a
    MongoDB of its own. That stack carries the run's labels, and whatever of it is left on any
    exit, an interrupt that ends its launcher at once included, goes like the run's others."""
    failure: BaseException | None = None
    try:
        with phases.phase(VISIBLE_IDS_RECIPE) as phase:
            run([tool("just"), VISIBLE_IDS_RECIPE], checkout, phase=phase)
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
    unit: GateUnit,
    snapshot: Path,
    results: Path,
    phases: PhaseLog,
    steps: list[str],
    verdict: str,
    body: Callable[[Path, PhaseLog], None],
    *,
    node: bool,
    dry_run: bool,
) -> int:
    """Print the plan; unless a dry run, run the body in a fresh snapshot of the unit's commit
    with the server's packages installed (and the Node packages when `node`), write its phases
    to `results`, then print the summary line, which names the run's scope."""
    where = snapshot.relative_to(ROOT).as_posix() if snapshot.is_relative_to(ROOT) else snapshot
    print("Gate plan:")
    plan_steps = [f"snapshot of {phases.commit} in {where} (installed packages kept)", *steps]
    plan_steps.append(f"phase timings, container samples and the JUnit report into {results}")
    for number, step in enumerate(plan_steps, start=1):
        print(f"  {number}. {step}")
    if dry_run:
        return 0
    failure: str | None = "interrupted"
    try:
        with phases.phase("snapshot"):
            prepare_snapshot(snapshot, unit.revision)
        with phases.phase("server-environment") as phase:
            run([tool("uv"), "sync", "--directory", "server", "--locked"], snapshot, phase=phase)
        if unit.stages & {Stage.SERVER_TESTS, Stage.DB_FREE_TESTS}:
            # The server runs the ResearchSpace tool from that tool's own environment, and its
            # tests skip without one: a lane that runs them makes it, never relying on what a
            # host's slot kept (31 Oct 2026: two skipped in the rest shard on khaleesi-wsl).
            with phases.phase("tool-environment") as phase:
                tool_folder = RESEARCHSPACE_TOOL_DIRECTORY.relative_to(REPOSITORY_ROOT).as_posix()
                run(
                    [tool("uv"), "sync", "--directory", tool_folder, "--locked"],
                    snapshot,
                    phase=phase,
                )
        if node:
            with phases.phase("node-packages") as phase:
                install_node_packages(snapshot, phase)
        body(snapshot, phases)
        failure = None
    except GateError as error:
        failure = str(error)
        raise
    finally:
        # Neither record hides the gate's own outcome, nor keeps the other from being made.
        try:
            phases.write(results, snapshot / "server" / OUTCOME_REPORT, failure)
        except OSError as error:
            print(f"\nThe phase log could not be written to {results}: {error}", flush=True)
        try:
            if (outputs := snapshot / CHECK_OUTPUTS).is_dir():
                shutil.copytree(outputs, results / CHECK_OUTPUTS_RESULT, dirs_exist_ok=True)
        except OSError as error:
            print(f"\nThe check outputs could not be copied to {results}: {error}", flush=True)
        if unit.clean:
            remove_tree(snapshot)
    print(f"\nGATE PASSED at {phases.commit} ({phases.run_id}), scope {phases.scope}: {verdict}.")
    return 0


def prepare_snapshot(snapshot: Path, commit: str) -> None:
    """The snapshot holds `commit`'s files, its installed packages kept, and the tracked-file
    list: archive and list name the commit itself, so a HEAD that moves meanwhile can't put
    another tree under its name (C3-06)."""
    git = tool("git")
    with subprocess.Popen(
        [git, "archive", "--format=tar", commit], cwd=ROOT, stdout=subprocess.PIPE
    ) as archive:
        refresh_snapshot(snapshot, snapshot.with_name(f"{snapshot.name}-kept"), archive)
    (snapshot / ".gate-head").write_text(commit, encoding="utf-8")
    # The snapshot is no git work tree: checks that list tracked files read this list instead.
    listing = [git, "ls-tree", "-r", "-z", "--name-only", commit]
    tracked = subprocess.run(listing, cwd=ROOT, capture_output=True, check=True).stdout
    (snapshot / TRACKED_FILES).write_bytes(tracked)


def plan(  # noqa: PLR0913
    unit: GateUnit,
    gate_run: GateRun,
    mongo_image: str,
    mongot_image: str,
    nrese_image: str,
    pytest: list[str],
    exclusions: dict[str, str],
    *,
    with_exchange: bool,
    build_nrese: bool = False,
) -> list[str]:
    """The steps after the snapshot."""
    steps = []
    if build_nrese:
        steps.append(
            f"just {NRESE_BUILD_RECIPE}: this host has no {nrese_image}, so build it once from "
            "the pinned OWL-RS commit; later gates here reuse it"
        )
    stack, profile = gate_run.search_stack, mongo_search.PROFILES[LANES[unit.lane].profile]
    steps.append(
        f"disposable MongoDB {mongo_image} as {stack.mongo} on a port Docker picks, a "
        f"single-node replica set, with mongot {mongot_image} as {stack.mongot} beside it on "
        f"network {stack.network} (MongoDB Search); data and index in memory "
        f"(mongod {profile.mongod_memory} with a {mongo_search.IN_MEMORY_OPLOG[1]} MB oplog, "
        f"mongot {profile.mongot_memory}; {profile.cpus} cpus each)"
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
    steps.append(
        f"if server tests fail (at most {RERUN_LIMIT}), rerun them once without xdist against the "
        "same databases and name each failed again or passed on rerun; the gate stays failed"
    )
    steps.extend(f"exclude {name}: {reason}" for name, reason in exclusions.items())
    labels = ", ".join(f"{key}={value}" for key, value in gate_run.labels.items())
    steps.append(f"label every container, volume and network with {labels}")
    steps.append(f"on every exit, remove exactly what carries {gate_run.run_id}")
    return steps
