# ruff: noqa: T201, S603, PLR0917
"""Gate command line and execution plan."""

from __future__ import annotations

import argparse
import subprocess
import sys
from typing import TYPE_CHECKING

import pinned_versions

from .common import (
    CHECK_RECIPE,
    CPU_LIMIT,
    EXCHANGE_PROJECT,
    EXCHANGE_TEST,
    KEPT_FOLDER,
    MEMORY_LIMIT,
    MONGO_CONTAINER,
    OPT_IN_EXCLUSIONS,
    OUTCOME_REPORT,
    OWNER_LABEL,
    ROOT,
    SNAPSHOT_FOLDER,
    TRACKED_FILES,
    GateError,
    run,
    tool,
)
from .containers import Exchange, test_against_databases
from .outcomes import forbidden_outcomes
from .snapshot import install_node_packages, refresh_snapshot, remove_tree

if TYPE_CHECKING:
    from pathlib import Path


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
    arguments = parser.parse_args(argv)
    try:
        return gate(arguments)
    except GateError as error:
        print(f"\nGATE FAILED: {error}", file=sys.stderr)
        return 1


def gate(arguments: argparse.Namespace) -> int:
    git, docker = tool("git"), tool("docker")
    head = run([git, "rev-parse", "--short", "HEAD"], ROOT, quiet=True).strip()
    versions = pinned_versions.parse(git_show(ROOT, pinned_versions.VERSIONS_FILE))
    mongo_image = versions.images["mongo"].reference
    exchange = Exchange.read(git_show(ROOT, "compose.exchange.yml"))
    nrese_image = nrese_image_tag()
    snapshot = ROOT / SNAPSHOT_FOLDER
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
        plan(arguments, head, mongo_image, nrese_image, exchange, pytest), start=1
    ):
        print(f"  {number}. {step}")
    if arguments.dry_run:
        return 0
    if not arguments.only_mongo:
        run([docker, "image", "inspect", nrese_image, "--format", "{{.Id}}"], ROOT, quiet=True)
    archive = subprocess.Popen(
        [git, "archive", "--format=tar", "HEAD"], cwd=ROOT, stdout=subprocess.PIPE
    )
    refresh_snapshot(snapshot, ROOT / KEPT_FOLDER, archive)
    (snapshot / ".gate-head").write_text(head, encoding="utf-8")
    # The snapshot is no git work tree: checks that list tracked files read this list instead.
    listing = [git, "ls-tree", "-r", "-z", "--name-only", "HEAD"]
    tracked = subprocess.run(listing, cwd=ROOT, capture_output=True, check=True).stdout
    (snapshot / TRACKED_FILES).write_bytes(tracked)
    try:
        run([tool("uv"), "sync", "--directory", "server", "--locked"], snapshot)
        if not arguments.tests:
            install_node_packages(snapshot)
            run([tool("just"), CHECK_RECIPE], snapshot)
        test_against_databases(arguments, snapshot, pytest, exchange, mongo_image, nrese_image)
        skipped = forbidden_outcomes(snapshot / "server" / OUTCOME_REPORT)
        if skipped:
            message = "required tests skipped or xfailed:\n  " + "\n  ".join(skipped)
            raise GateError(message)
    finally:
        if arguments.clean:
            remove_tree(snapshot)
    print(f"\nGATE PASSED at {head}: required outcomes passed. Excluded: {', '.join(exclusions)}.")
    return 0


def plan(  # noqa: PLR0913
    arguments: argparse.Namespace,
    head: str,
    mongo_image: str,
    nrese_image: str,
    exchange: Exchange,
    pytest: list[str],
) -> list[str]:
    steps = [f"snapshot of HEAD {head} in {SNAPSHOT_FOLDER.as_posix()} (installed packages kept)"]
    if not arguments.tests:
        steps.append(f"just {CHECK_RECIPE}")
    steps.append(
        f"disposable MongoDB {mongo_image} as {MONGO_CONTAINER} "
        f"({OWNER_LABEL}, {MEMORY_LIMIT}, {CPU_LIMIT} cpus)"
    )
    if not arguments.only_mongo:
        steps.append(
            f"exchange stack as project {EXCHANGE_PROJECT}: QLever on {exchange.qlever_port}, "
            f"NRESE ({nrese_image}) on {exchange.nrese_port}"
        )
    steps.append("uv " + " ".join(pytest[1:]))
    steps.append("fail on a skip or xfail of any mongo_integration or exchange test")
    steps.extend(f"exclude {name}: {reason}" for name, reason in OPT_IN_EXCLUSIONS.items())
    if arguments.only_mongo:
        steps.append(f"exclude {EXCHANGE_TEST}: --only-mongo leaves the exchange stack out")
    steps.append("remove the containers, their volumes and the project")
    return steps
