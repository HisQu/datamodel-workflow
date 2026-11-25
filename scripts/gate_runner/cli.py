# ruff: noqa: T201
"""Gate command line: the options, read once into a typed request, and the routing of its units
(plan.py), one for each lane, to fleet jobs or this host."""

from __future__ import annotations

import argparse
import contextlib
import secrets
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from . import confirm, fleet, fleet_set, levels, plan, proof
from .common import (
    ROOT,
    GateError,
    capture,
    commit_environment,
    default_workers,
    head,
    run,
    tool,
)
from .local_run import local_gate, prepare_snapshot, tracked_at
from .phases import PhaseLog, Scope
from .static_checks import QUICK_GROUP, check_recipes, leaf_table, run_static_checks

if TYPE_CHECKING:
    from collections.abc import Callable

DEFAULT_DEADLINE_MINUTES = 180
# DMW's own bound on a lane's queue wait, declared to the fleet; a gate not started in two days
# decides nothing any more.
DEFAULT_START_DEADLINE_MINUTES = 2880


def positive_integer(text: str) -> int:
    value = int(text)
    if value < 1:
        message = f"{value} is not a positive number"
        raise argparse.ArgumentTypeError(message)
    return value


def parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "The gate before a push, on clean snapshots of HEAD, one fleet job for each lane "
            "(scripts/gate_runner/plan.py):\nwithout --purpose, a builder's checks (the static "
            "lane, the server tests the change mirrors, the\nstages its paths select); with "
            "--purpose build or merge, every lane the change selects. Here only\nwith --local "
            "or when the fleet can't be reached. A gate whose HEAD lacks origin/v2 checks HEAD\n"
            "merged onto it; --purpose merge refuses such a HEAD."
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
    parser.add_argument(
        "--tests",
        nargs="+",
        metavar="PATH",
        help="server test paths, one fleet job; no other lane but those of --stages",
    )
    parser.add_argument(
        "--stages",
        nargs="+",
        metavar="LANE",
        help=f"stage lanes ({', '.join(plan.STAGE_LANES)}), each a fleet job; no other lane "
        "but that of --tests; static runs static checks without database-free server tests",
    )
    parser.add_argument(
        "--proof",
        nargs="+",
        action="extend",  # repeated, every value counts: a second one dropped the first (17 Nov)
        metavar="PATH",
        help="a red proof: these test files of HEAD (from the repository root: "
        f"{proof.TEST_FILES}; `::test` allowed) on the unchanged code (--at, default origin/v2), "
        "one small fleet job; it passes when each fails on its own",
    )
    parser.add_argument(
        "--at",
        metavar="COMMIT",
        help="the commit to gate instead of HEAD; with --proof, the code its tests run on",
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
        "--local",
        action="store_true",
        help="run the lanes here, one after another, not on the fleet",
    )
    parser.add_argument(
        "--purpose",
        choices=list(plan.Purpose),
        help="a full gate: every lane the change selects (build: a builder's L3 proof; merge)",
    )
    parser.add_argument("--decides", help="with --purpose merge: what this gate decides")
    parser.add_argument(
        "--deadline",
        type=positive_integer,
        default=DEFAULT_DEADLINE_MINUTES,
        metavar="MINUTES",
        help="how long each lane may run once started, the fleet's step deadline "
        "(default %(default)s)",
    )
    parser.add_argument(
        "--start-deadline",
        type=positive_integer,
        default=DEFAULT_START_DEADLINE_MINUTES,
        metavar="MINUTES",
        help="how long each lane may wait in the fleet's queue before the fleet ends it, its "
        "start deadline (default %(default)s)",
    )
    parser.add_argument(
        "--again",
        action="store_true",
        help="ask the fleet anew what it answered already: by default the same commit and options "
        "re-attach to the gate the fleet holds, or report its end",
    )
    parser.add_argument(
        "--confirm",
        action="append",
        metavar="JOB[#RUN]",
        help="with the same commit and options as the gate whose lane JOB failed: run that lane "
        "on another host than the one it failed on, a repair the fleet admits (its spec 12), and "
        "every other lane as it is; once for each failed lane (gate_runner/confirm.py)",
    )
    # The step of a fleet job fleet.job builds: its unit is in the environment, not in options.
    parser.add_argument("--fleet-job", action="store_true", help=argparse.SUPPRESS)
    return parser


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    options = parser()
    arguments, unknown = options.parse_known_args(argv)
    if arguments.fleet_job:
        # Decided where it was submitted: the job runs its unit, deciding nothing (GR-1). Its
        # verdict stays inside the log the waiting side reads, also when it can't read its plan.
        with fleet.logged_to_job_results():
            return verdict(lambda: local_gate(job_unit(unknown), fleet_job=True))
    if unknown:
        options.error(f"unrecognized arguments: {' '.join(unknown)}")
    if arguments.plan or arguments.raise_to or arguments.reason:
        return change_plan(arguments)
    return verdict(lambda: routed(arguments))


def job_unit(unknown: list[str]) -> plan.GateUnit:
    """Inside a fleet job: the unit it was given. An older `just gate` passed options instead,
    which this gate no longer reads (`--stack-profile`, `--packaged-install` and others)."""
    if unknown:
        message = (
            f"this job's options {' '.join(unknown)} are no longer read: {plan.OLDER_SUBMITTER}"
        )
        raise GateError(message)
    return plan.GateUnit.from_environment()


def verdict(gate: Callable[[], int]) -> int:
    try:
        return gate()
    except GateError as error:
        print(f"\nGATE FAILED: {error}", file=sys.stderr)
        return 1


def routed(arguments: argparse.Namespace) -> int:
    """Plan the units once, in this checkout, refused before anything is queued or claimed; then
    run them as fleet jobs or, without the fleet, here. HEAD and the integration commit are read
    once: the commit classified is the one gated (Sol r1, 31 Oct 2026). `--at` names another
    commit than HEAD; `--proof` takes its own route (proved)."""
    request = requested(arguments)
    if arguments.proof:
        return proved(arguments)
    tip = commit_at(arguments.at) if arguments.at else head(short=False)
    if missing := unknown_tests(tip, request.tests):
        message = f"--tests names nothing under server/ at {tip[:9]}: {'; '.join(missing)}"
        raise GateError(message)
    integration = levels.resolved(ROOT, levels.INTEGRATION_REF)
    # On the fleet or, without one, here: a merge gate's tip is what the push fast-forwards to.
    if request.purpose is plan.Purpose.MERGE and not contains(tip, integration):
        message = f"merge {levels.INTEGRATION_REF} first: a merge gate's tip must contain it"
        raise GateError(message)
    # Without an integration commit there is no change to classify: every lane runs.
    found = None if integration is None else levels.classified(ROOT, tip, integration)
    # What its checks compare with: the tip's merge base with the integration commit.
    base = None if found is None else found.change.base
    units = tuple(replace(unit, base=base) for unit in plan.units_for(request, tip, found))
    if arguments.confirm and (arguments.local or fleet.fleet_cli() is None):
        message = "--confirm reruns a fleet lane on another host: it needs the fleet"
        raise GateError(message)
    if arguments.local:
        return here(units, dry_run=arguments.dry_run)
    if (cli := fleet.fleet_cli()) is None:
        print(f"No fleet CLI ({fleet.CLI_VARIABLE}, or `fleet` on PATH): the gate runs on this PC.")
        return here(units, dry_run=arguments.dry_run)
    if stale := stale_gate_code(tip, integration):
        message = (
            f"merge {levels.INTEGRATION_REF} first: HEAD lacks it, and the gate code this checkout "
            f"runs differs from its: {', '.join(stale)}"
        )
        raise GateError(message)
    gated = gated_commit(request.purpose, tip, integration)
    # The gated commit holds the integration commit, so that is its merge base with it.
    units = tuple(replace(unit, revision=gated, base=integration) for unit in units)
    deadlines, again = bounds(arguments), asked_again(arguments)
    confirms = confirm.confirmations(cli, units, arguments.confirm or (), ROOT, deadlines)
    if arguments.dry_run:
        payload = fleet_set.gate_set(units, ROOT, deadlines, again=again, confirms=confirms)
        print(f"Fleet set (a dry run submits nothing):\n{fleet_set.set_text(payload)}")
        return 0
    if request.purpose is not plan.Purpose.MERGE:
        # A merge gate's branches passed these as builders' gates already.
        quick_checks(tip, base)
    code = fleet_set.run_set(cli, units, ROOT, deadlines, again=again, confirms=confirms)
    if code is None:
        # Said aloud to run here instead: the same units, at the same commit.
        print("The fleet's coordinator can't be reached: the gate runs on this PC.")
        return here(units)
    return code


def bounds(arguments: argparse.Namespace) -> fleet.Deadlines:
    return fleet.Deadlines(arguments.deadline, arguments.start_deadline)


def asked_again(arguments: argparse.Namespace) -> str:
    """A new question only when asked for: the same commit and options otherwise re-attach."""
    return secrets.token_hex(4) if arguments.again else ""


def commit_at(name: str) -> str:
    """The full commit `name` names here, or refused."""
    found = capture(
        [tool("git"), "rev-parse", "--verify", "--quiet", f"{name}^{{commit}}"], cwd=ROOT
    )
    if found.returncode != 0 or not found.stdout.strip():
        message = f"--at {name!r} names no commit here"
        raise GateError(message)
    return found.stdout.strip()


def proved(arguments: argparse.Namespace) -> int:
    """`--proof`: HEAD's named tests laid on the base (--at, else origin/v2) as a proof commit,
    run as one fleet job (proof.py) whose own ref fleet_set.run_set makes and deletes; without
    the fleet, here. The job runs the base's gate, so a base whose gate differs from the one this
    checkout runs is refused first (Sol r1 S1), as a gate behind origin/v2 is."""
    if arguments.confirm:
        message = "--confirm reruns a gate's lane, not a proof: a proof's commit changes anyway"
        raise GateError(message)
    items = proof.proof_items(arguments.proof)
    tip = head(short=False)
    base = (
        commit_at(arguments.at) if arguments.at else levels.resolved(ROOT, levels.INTEGRATION_REF)
    )
    if base is None:
        message = f"no {levels.INTEGRATION_REF} to lay the proof on: `git fetch origin`, or --at"
        raise GateError(message)
    if differing := gate_code_beside(base):
        message = (
            f"a proof runs the gate of its base {base[:9]}, which differs from this checkout's: "
            f"{', '.join(differing)}; merge {levels.INTEGRATION_REF}, or --at a base with this gate"
        )
        raise GateError(message)
    made = proof.proof_commit(ROOT, base, tip, items)
    unit = proof.proof_unit(made, items, arguments.workers)
    print(f"Proof {made[:9]}: {', '.join(items)} of HEAD {tip[:9]} on {base[:9]}.")
    cli = fleet.fleet_cli()
    if arguments.local or cli is None:
        return here((unit,), dry_run=arguments.dry_run)
    refs, deadlines, again = proof.proof_refs(ROOT), bounds(arguments), asked_again(arguments)
    if arguments.dry_run:
        payload = fleet_set.gate_set((unit,), ROOT, deadlines, again=again, tracks=refs)
        print(f"Fleet set (a dry run submits nothing):\n{fleet_set.set_text(payload)}")
        return 0
    code = fleet_set.run_set(cli, (unit,), ROOT, deadlines, again=again, tracks=refs)
    if code is None:
        print("The fleet's coordinator can't be reached: the proof runs on this PC.")
        return here((unit,))
    return code


def posix_test(test: str) -> str:
    """A --tests path with `/` between its parts, as git's tree and a Linux job's pytest read it,
    also when written on Windows with `\\` (Sol r1 on QL-G1); a node id keeps its test part."""
    path, separator, name = test.partition("::")
    return path.replace("\\", "/") + separator + name


def unknown_tests(tip: str, tests: tuple[str, ...]) -> list[str]:
    """Each --tests path that names nothing under server/ at `tip`, which pytest under server/
    would collect nothing from (QL-G1, dmw-gate-focused-a3d4c5a6-da02: exit 5 after a fleet
    round); a node id names its file, and a path given from the repository root says the right
    one."""
    unknown: list[str] = []
    for test in tests:
        path = test.split("::", 1)[0].rstrip("/")
        if tracked_at(tip, f"server/{path}"):
            continue
        fixed = path.removeprefix("server/")
        known = path != fixed and tracked_at(tip, f"server/{fixed}")
        unknown.append(f"{test} (relative to server/: {fixed})" if known else test)
    return unknown


def quick_checks(tip: str, base: str | None) -> None:
    """The static leaves that take seconds and need no installed packages (QUICK_GROUP), on this
    PC against the committed tip, before a builder's gate submits anything: a failure costs no
    fleet round (four builders lost one each to check-file-size alone, 31 Oct 2026). In place
    when the tree holds nothing uncommitted and the tip is HEAD, else in an archive of the tip
    (`--at`)."""
    started = time.monotonic()
    status = capture([tool("git"), "status", "--porcelain"], cwd=ROOT)
    with contextlib.ExitStack() as stack:
        tree = ROOT
        if status.returncode != 0 or status.stdout.strip() or tip != head(short=False):
            folder = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="dmw-quick-")))
            tree = folder / "tip"
            prepare_snapshot(tree, tip, base)
        leaves = check_recipes(tree, group=QUICK_GROUP)
        phases = PhaseLog("quick-checks", tip[:9], Scope.STATIC_ONLY)
        try:
            run_static_checks(tree, phases, keep_going=True, recipes=leaves)
        except GateError as failure:
            print(f"\nThe quick checks on this PC, leaf by leaf:\n{leaf_table(leaves, phases)}")
            message = f"the quick checks failed on this PC, so nothing was submitted: {failure}"
            raise GateError(message) from failure
    seconds = time.monotonic() - started
    print(f"Quick checks passed on this PC in {seconds:.0f} s: {', '.join(leaves)}.", flush=True)


def stale_gate_code(tip: str, integration: str | None) -> list[str]:
    """The files of the gate's own code that differ from the integration commit's while `tip`
    lacks it: such a checkout would plan and submit with code the integration has replaced (S4's
    branch submitted a retired job shape, 31 Oct 2026). A branch's own changes to that code
    pass once it holds the integration commit."""
    if integration is None or contains(tip, integration):
        return []
    return gate_code_beside(integration)


def gate_code_beside(commit: str) -> list[str]:
    """The files of the gate's own code this process runs that differ from `commit`'s."""
    if not (running := gate_code()):
        return []
    differing = run([tool("git"), "diff", "--name-only", commit, "--", *running], ROOT, quiet=True)
    return differing.split()


def gate_code() -> list[str]:
    """The files under scripts/ this process loaded, relative to the repository."""
    scripts = ROOT / "scripts"
    return sorted(
        {
            path.relative_to(ROOT).as_posix()
            for module in tuple(sys.modules.values())
            if (name := getattr(module, "__file__", None))
            and (path := Path(name).resolve()).is_relative_to(scripts)
        }
    )


def here(units: tuple[plan.GateUnit, ...], *, dry_run: bool = False) -> int:
    """Each unit on this PC, one after another; the first that fails ends the gate. A lane that
    runs only on Windows (the tray, F2) is refused elsewhere before any lane runs."""
    windows_only = [unit.lane for unit in units if not plan.LANES[unit.lane].linux]
    if windows_only and sys.platform != "win32":
        message = f"lanes {', '.join(windows_only)} run only on Windows: gate on the fleet."
        raise GateError(message)
    for unit in units:
        if (code := local_gate(unit, fleet_job=False, dry_run=dry_run)) != 0:
            return code
    return 0


def requested(arguments: argparse.Namespace) -> plan.Request:
    """The options as a typed request; combinations no run can honour are refused here, the
    purpose first, then what no commit changes (plan.Request)."""
    purpose = None if arguments.purpose is None else plan.Purpose(arguments.purpose)
    if arguments.proof and (arguments.tests or arguments.stages or purpose or arguments.decides):
        message = (
            "--proof runs only the tests it names: no --tests, --stages, --purpose or --decides."
        )
        raise GateError(message)
    if arguments.plan and arguments.at:
        message = "--plan reads HEAD; --at names another commit to gate."
        raise GateError(message)
    if arguments.plan and (purpose or arguments.decides is not None):
        message = "--plan takes no --purpose or --decides: it prints what each one runs."
        raise GateError(message)
    if arguments.local and purpose is plan.Purpose.MERGE:
        message = "--purpose merge runs on the fleet, not with --local."
        raise GateError(message)
    if purpose is plan.Purpose.MERGE and not (arguments.decides or "").strip():
        message = "--purpose merge requires --decides TEXT: what this gate decides."
        raise GateError(message)
    if arguments.decides is not None and purpose is not plan.Purpose.MERGE:
        message = "--decides requires --purpose merge."
        raise GateError(message)
    return plan.Request(
        purpose=purpose,
        decides=arguments.decides,
        tests=tuple(posix_test(test) for test in arguments.tests or ()),
        stages=tuple(dict.fromkeys(arguments.stages or ())),
        workers=arguments.workers,
        clean=arguments.clean,
    )


def change_plan(arguments: argparse.Namespace) -> int:
    """`--plan`: HEAD's change level, what it asks, and the lanes each gate runs, computed in
    this checkout."""
    try:
        found = planned(arguments)
        print(levels.plan_text(found))
        for name, request in (
            ("`just gate`", plan.Request()),
            ("`just gate --purpose merge`", plan.Request(purpose=plan.Purpose.MERGE)),
        ):
            units = plan.units_for(request, found.change.head, found)
            print(f"{name} runs: {'; '.join(lane_text(unit) for unit in units)}.")
    except GateError as error:
        print(f"\nPLAN FAILED: {error}", file=sys.stderr)
        return 1
    return 0


def lane_text(unit: plan.GateUnit) -> str:
    named = f": {' '.join(unit.tests)}" if unit.tests else ""
    return f"{unit.label} ({', '.join(sorted(unit.stages))}{named})"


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
    since can't swap in another commit (r4 R4-1). The merge is the same commit on every run:
    its author, committer and dates come from its parents, never from the clock or the
    environment, so a rerun asks the fleet the same question (fleet_set.py)."""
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
    argv = [git, "commit-tree", tree, *parents, "-m", message]
    commit = run(argv, ROOT, commit_environment(ROOT, tip, integration), quiet=True).strip()
    print(f"Gating {commit[:8]}: {message.removeprefix('gate: ')}.")
    return commit
