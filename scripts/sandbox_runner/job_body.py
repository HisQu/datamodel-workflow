# ruff: noqa: T201
"""The sandbox's job steps on their fleet host, and what they share. A job runs this tool from
its own commit (the job's checkout) and tests the app at the walk's commit: the app's files and
installed packages in the host's snapshot slot (the gate's), the stack, its seed restored or
built. A walk job then drives its walk headless and writes `summary.json`, shots and logs into
the job's results (held.py holds a stack instead). A walk with `connectors` runs them with a
real agent around its walks (paired). Fleet hosts are Linux; a step stops itself at its
deadline and on `fleet cancel` (SIGTERM), and its `with` blocks tear down, which no later
signal cuts."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import signal
import socket
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from browser_namespace import NamespaceError, isolated
from docker_command import UNANSWERED_EXIT, DockerUnanswered
from gate_runner import checkout_commit, fleet
from gate_runner.common import ROOT, GateError, head, run, tool
from gate_runner.local_run import prepare_snapshot
from gate_runner.snapshot import claimed_snapshot, install_node_packages

from . import SandboxError, connectors, keychain, seeds
from .mapping_input import MappingInput, from_file, read_mapping
from .stack import Service, Stack
from .walks import Walk, digest

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from types import FrameType

# Relative to frontend/, where its playwright-core is installed.
DRIVER: Final = "scripts/sandbox/drive.ts"
# This tool's driver and every file of its own it imports: a walk lays them over an app's files
# at another commit, which may lack them (Sol r1, 1 Nov 2026; test_sandbox_driver.py).
DRIVER_FILES: Final = (
    DRIVER,
    "scripts/sandbox/walk.ts",
    "scripts/sandbox/walkActions.ts",
    "scripts/sandbox/walkFormat.ts",
    "scripts/sandbox/walkOutput.ts",
    "scripts/sandbox/crop.ts",
    "scripts/sandbox/rowLayout.ts",
    "scripts/networkChange.mjs",
    "scripts/disposableTarget.mjs",
)
SUMMARY_FILE: Final = "summary.json"
WALK_RESULT_FILE: Final = "walk.json"
# The connector built from the app's commit (`npm run build` in connector/).
CONNECTOR_ENTRY: Final = "connector/dist/cli/main.js"
# A step's outcomes that end it with exit 0.
SUCCEEDED: Final = frozenset({"passed", "up", "held"})


@dataclass(frozen=True, slots=True)
class WalkJob:
    """What a walk job's step was given: its walks, run in turn on one stack with one seed,
    the app's commit, and the tool's, which it runs from."""

    walks: tuple[Walk, ...]
    recipe: seeds.SeedRecipe
    app_commit: str
    tool_commit: str


class JobStopped(BaseException):
    """The step's deadline passed, or the fleet cancelled the job: unwind and tear down."""


def stop_job(signal_number: int, _frame: FrameType | None) -> None:
    """The first stop unwinds the step; every later one is ignored, so its teardown runs to its
    end. `fleet cancel` signals the step's process group, then stops the job's slice, which
    signals every process left in it again (the fleet's host agent, posix.stop)."""
    ignore_stops()
    raise JobStopped(signal.Signals(signal_number).name)


def ignore_stops() -> None:
    """From now on neither `fleet cancel` nor the deadline interrupts the step: it is ending."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    if sys.platform != "win32":
        signal.alarm(0)
        signal.signal(signal.SIGALRM, signal.SIG_IGN)


def stop_at(deadline_minutes: int) -> None:
    """From now on, `fleet cancel` (SIGTERM) and the deadline (SIGALRM) unwind the step;
    0 minutes lifts the deadline."""
    if sys.platform == "win32":
        message = "the sandbox job runs on the fleet's Linux hosts"
        raise SandboxError(message)
    else:  # noqa: RET506 - mypy checks each platform's branch only where it runs
        signal.signal(signal.SIGTERM, stop_job)
        signal.signal(signal.SIGALRM, stop_job)
        signal.alarm(deadline_minutes * 60)


def new_summary(app_commit: str) -> dict[str, object]:
    return {
        "commit": app_commit,
        "tool_commit": head(short=False),
        "host": socket.gethostname(),
        "job": os.environ.get("FLEET_JOB", ""),
        "outcome": "interrupted",
    }


def run_step(
    summary_file: Path, summary: dict[str, object], deadline_minutes: int, body: Callable[[], str]
) -> int:
    """One step under its deadline: `body` returns its outcome, a failure becomes one, and the
    summary is written on every exit; 0 for an outcome in SUCCEEDED. An error the tool didn't
    expect goes on after the summary names it (its traceback goes to the step's stderr, which
    the job's results don't keep). A Docker that didn't answer ends it with the fleet's own exit
    code for that (docker_command)."""
    stop_at(deadline_minutes)
    started = time.monotonic()
    unanswered = False
    try:
        summary["outcome"] = body()
    except (SandboxError, GateError, JobStopped, NamespaceError, DockerUnanswered) as error:
        unanswered = isinstance(error, DockerUnanswered)
        summary["outcome"] = f"failed: {error}"
        print(f"\nSANDBOX FAILED: {error}", file=sys.stderr)
    except Exception as error:
        summary["outcome"] = f"failed unexpectedly: {type(error).__name__}: {error}"
        print(f"\nSANDBOX FAILED UNEXPECTEDLY: {type(error).__name__}: {error}", flush=True)
        raise
    finally:
        ignore_stops()
        summary["seconds"] = round(time.monotonic() - started)
        text = json.dumps(summary, indent=2)  # noqa: TID251 - the job runs on bare Python
        summary_file.write_text(text, encoding="utf-8")
    if unanswered:
        return UNANSWERED_EXIT
    return 0 if summary["outcome"] in SUCCEEDED else 1


@contextlib.contextmanager
def prepared_app(app_commit: str, tool_commit: str, *, browser: bool) -> Iterator[Path]:
    """A snapshot slot holding the app's files at its commit, its packages installed (and the
    headless browser, for a walk), and this tool's walk driver among them (DRIVER_FILES), so the
    driver loads the app's own playwright-core. First the job's log names its checkout, refused
    unless it holds the tool's tree and carries the app's commit (checkout_commit.identity)."""
    print(checkout_commit.identity(ROOT, tool_commit, [app_commit]), flush=True)
    with claimed_snapshot(fleet.HOST_SNAPSHOTS.expanduser()) as files:
        prepare_snapshot(files, app_commit)
        for name in DRIVER_FILES:
            staged = files / "frontend" / name
            staged.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "frontend" / name, staged)
        run([tool("uv"), "sync", "--directory", "server", "--locked"], files)
        install_node_packages(files)
        if browser:
            run([tool("just"), "check-browser"], files)
        yield files


def configure_provenance(stack: Stack, recipe: seeds.SeedRecipe) -> MappingInput | None:
    """Reapply the declared bytes before seeding or the existing up/hold handoff."""
    if isinstance(recipe, seeds.StagedSeed):
        mapping = read_mapping(stack.files, recipe.module)
    elif recipe.provenance_mapping_file is not None:
        mapping = from_file(stack.files, recipe.provenance_mapping_file)
    else:
        mapping = None
    if mapping is not None:
        mapping_file = stack.scratch / "fixture-provenance.toml"
        if os.path.lexists(mapping_file):
            if (
                mapping_file.is_symlink()
                or getattr(mapping_file.lstat(), "st_file_attributes", 0) & 0x400
                or mapping_file.read_bytes() != mapping.content
            ):
                message = "retained fixture mapping differs from declared input"
                raise SandboxError(message)
        else:
            with mapping_file.open("xb") as retained:
                retained.write(mapping.content)
        # The app's own parser validates the exact retained bytes in its installed environment.
        seeds.run_seed_command(
            [
                tool("uv"),
                "run",
                "--no-sync",
                "--directory",
                "server",
                "python",
                "-c",
                (
                    "import sys; "
                    "from dmw.data.knowledge.graphs.mapping import load_provenance_mapping; "
                    "load_provenance_mapping(sys.argv[1])"
                ),
                str(mapping_file),
            ],
            stack.files,
            stack.logs,
            stack.server_environment(),
            None,
        )
        mapping_file.chmod(0o444)
        stack.provenance_mapping = mapping_file
        stack.configuration.write_text(stack.server_configuration(), encoding="utf-8")
    elif (stack.scratch / "fixture-provenance.toml").exists():
        message = "retained fixture mapping has no declaration"
        raise SandboxError(message)
    return mapping


def seed_stack(
    stack: Stack, recipe: seeds.SeedRecipe, app_commit: str, seed_files: Path, *, held: bool = False
) -> dict[str, object]:
    """One configuration for stage, server and either a built or restored seed; a held stack's
    (`held`) under a key of its own, its people with the cast's held password."""
    seeded = time.monotonic()
    mapping = configure_provenance(stack, recipe)
    key = seeds.snapshot_key(recipe, ROOT, app_commit, stack.files, mapping, held=held)
    snapshot = seeds.stored(recipe, key)
    if snapshot is not None:
        seeds.restore(stack, snapshot, seed_files)
    else:
        seeds.build(recipe, key, stack, git_objects(), seed_files, held=held)
    return {
        "recipe": recipe.name,
        "key": key,
        "restored": snapshot is not None,
        "seconds": round(time.monotonic() - seeded),
        "provenance_mapping": None
        if mapping is None
        else {
            "file": mapping.declaration,
            "sha256": mapping.digest,
        },
    }


def run_walk_job(job: WalkJob, deadline_minutes: int) -> int:
    """A walk job's step; 0 when every walk ran to its end and the stack went."""
    results = Path(os.environ["FLEET_OUT"])
    (results / "logs").mkdir(parents=True, exist_ok=True)
    summary = new_summary(job.app_commit)

    def body() -> str:
        started = time.monotonic()
        with prepared_app(job.app_commit, job.tool_commit, browser=True) as files:
            summary["setup_seconds"] = round(time.monotonic() - started)
            failed = walks_on_stack(files, results, job, summary)
        return "passed" if not failed else f"walks failed: {', '.join(failed)}"

    return run_step(results / SUMMARY_FILE, summary, deadline_minutes, body)


def walks_on_stack(
    files: Path, results: Path, job: WalkJob, summary: dict[str, object]
) -> list[str]:
    """The stack with the seed, then each walk in turn, each into its own folder of the
    results; the names of the walks that failed. The stack's scratch (its configuration, data
    folder and the job's own seed files) goes with it."""
    labels = {"fleet.job": os.environ.get("FLEET_JOB", "none")}
    name = f"dmw-sandbox-{os.getpid()}"
    with (
        tempfile.TemporaryDirectory(prefix="dmw-sandbox-") as folder,
        Stack(files, Path(folder), results / "logs", name, labels) as stack,
    ):
        seed_files = Path(folder) / "seed"
        seed_files.mkdir()
        summary["seed"] = seed_stack(stack, job.recipe, job.app_commit, seed_files)
        stack.start_app()
        # In the summary from the start, each walk added as it ends, so a stop keeps the earlier.
        walked: list[dict[str, object]] = []
        summary["walks"] = walked
        people = tuple(dict.fromkeys(person for walk in job.walks for person in walk.connectors))
        scripted = any(walk.scripted_agent for walk in job.walks)
        with paired(
            stack, seed_files / seeds.ACCOUNTS_FILE, people, Path(folder), scripted=scripted
        ):
            walked.extend(walk_once(stack, seed_files, results, walk) for walk in job.walks)
        return [str(each["name"]) for each in walked if each["outcome"] != "passed"]


@contextlib.contextmanager
def paired(
    stack: Stack, accounts_file: Path, people: tuple[str, ...], folder: Path, *, scripted: bool
) -> Iterator[None]:
    """Each person's connector, built from the app's commit, paired and running on this host with
    the host's own Codex sign-in in the job's own keychain, and the scripted agent beside Codex
    if a walk asks (`scripted_agent`), while the walks run; then stopped, made to forget the
    stack, and its login link removed. No people: nothing."""
    if not people:
        yield
        return
    shutil.rmtree(stack.files / "connector" / "dist", ignore_errors=True)
    run([tool("npm"), "--prefix", "connector", "run", "build"], stack.files)
    wheels = connectors.release_wheels(stack.files, folder / "tool-wheels")
    configuration = connectors.with_tool_wheels(connectors.HOST_CONFIGURATION, wheels)
    command = [tool("node"), str(stack.files / CONNECTOR_ENTRY)]
    accounts = connectors.accounts_in(accounts_file)
    if unknown := [person for person in people if person not in accounts]:
        message = f"`connectors`: the seed made no {', '.join(unknown)}"
        raise SandboxError(message)
    logins = connectors.host_logins()
    if scripted:
        configuration = connectors.with_scripted_agent(configuration, tool("node"), stack.files)
    attempted: list[connectors.Connector] = []
    running: list[Service] = []
    with keychain.private_keychain(folder / "keychain", stack.logs / "keychain.log") as variables:
        try:
            for person in people:
                account = accounts[person]
                log = stack.logs / f"connector-{person}.log"
                connector = connectors.Connector(
                    connectors.label_of(account), folder / "connectors" / person, log, variables
                )
                attempted.append(connector)
                connectors.prepared(connector, logins, configuration)
                connectors.pair(command, connector, stack.origin, account)
                running.append(connectors.started(command, connector, stack.origin))
            yield
        finally:
            for service in running:
                service.stop()
            for connector in attempted:
                answer = connectors.forget(command, connector, stack.origin)
                print(f"{connector.label} forgot {stack.origin}: {answer}", flush=True)
                connectors.unlinked(connector.data, logins)
            # Evidence that the walks left the host's sign-in where it was (presence only).
            kept = all((home / "auth.json").is_file() for home in logins.values())
            print(f"The host's Codex sign-in is {'still' if kept else 'NO LONGER'} in its home.")


def walk_once(stack: Stack, seed_files: Path, results: Path, walk: Walk) -> dict[str, object]:
    """One walk's driver run, into `results/<walk>/`; what the summary says about it, with the
    host's load as it starts (D2b's evidence)."""
    out = results / walk.name
    out.mkdir(parents=True, exist_ok=True)
    walk_file = out / "walk-file.json"
    walk_file.write_text(walk.text, encoding="utf-8")
    pages = seed_files / seeds.PAGES_FILE
    argv = [
        tool("node"), DRIVER, str(walk_file),
        "--origin", stack.origin,
        "--accounts", str(seed_files / seeds.ACCOUNTS_FILE),
        "--out", str(out),
        *(["--pages", str(pages)] if pages.is_file() else []),
    ]  # fmt: skip
    load = Path("/proc/loadavg")
    record: dict[str, object] = {
        "name": walk.name,
        "sha256": digest(walk.text),
        "load": load.read_text(encoding="utf-8").split()[:3] if load.is_file() else None,
    }
    started = time.monotonic()
    driver: Service | None = None
    # The browser in a network namespace of its own, out of reach of the host's changes (D3).
    with isolated(argv, stack.web_port) as (command, network):
        record["browser_network"] = network
        try:
            log = stack.logs / f"drive-{walk.name}.log"
            # The browser's stderr in the walk's log too: a stall shows what Chromium said (D2b).
            environment = {**os.environ, "DEBUG": "pw:browser"}
            driver = Service(command, stack.files / "frontend", environment, log)
            code = driver.wait()
        finally:
            if driver is not None:
                driver.stop()
    record["seconds"] = round(time.monotonic() - started)
    record["outcome"] = "passed" if code == 0 else "failed"
    if walk.after is not None:
        record["after"] = after_walk(stack, seed_files, out / "after", walk)
        if record["after"] != "passed":
            record["outcome"] = "failed"
    walked_file = out / WALK_RESULT_FILE
    if walked_file.is_file():
        walked = json.loads(walked_file.read_text(encoding="utf-8"))
        record["segments"] = walked["segments"]
        # A walk that couldn't go on at all (no browser, or the browser gone) says why.
        if "failed" in walked:
            record["failed"] = walked["failed"]
        # Answers the walk staged (`respond`): its shots show the web app, not the server.
        if "staged" in walked:
            record["staged"] = walked["staged"]
    return record


def after_walk(stack: Stack, seed_files: Path, out: Path, walk: Walk) -> str:
    """The module the walk names in `after`, run against the still running app as
    `python -m <module> --sandbox-after`, given its origin, the seed's files (whom it may sign
    in as) and `out`, the walk's results' folder for what it reads (sandbox_seed.after_walk);
    logged to logs/after-<walk>.log. "passed", or why it failed."""
    environment = {
        **stack.server_environment(),
        "SANDBOX_ORIGIN": stack.origin,
        seeds.SEED_OUT_VARIABLE: str(seed_files),
        "SANDBOX_AFTER_OUT": str(out),
    }
    argv = [
        tool("uv"), "run", "--no-sync", "--directory", "server",
        "python", "-m", str(walk.after), "--sandbox-after",
    ]  # fmt: skip
    log = f"after-{walk.name}.log"
    try:
        seeds.run_seed_command(argv, stack.files, stack.logs, environment, None, log=log)
    except SandboxError as error:
        return f"failed: {error}"
    return "passed"


def git_objects() -> Path:
    """The repository the fleet staged the job's checkout into, RG_data's commit carried along:
    an object source for `just seed-rg` (gta_input.py reads GTA's pin from it the same way)."""
    common = [tool("git"), "rev-parse", "--path-format=absolute", "--git-common-dir"]
    return Path(run(common, ROOT, quiet=True).strip())
