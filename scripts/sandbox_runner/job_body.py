# ruff: noqa: T201
"""The sandbox's job steps on their fleet host, and what they share. A job runs this tool from
its own commit (the job's checkout) and tests the app at the walk's commit: the app's files and
installed packages in the host's snapshot slot (the gate's), the stack, its seed restored or
built. A walk job then drives its walk headless and writes `summary.json`, shots and logs into
the job's results (held.py holds a stack instead). A walk with `connectors` runs them with a
real agent around its walks (paired), and its `exports` go into the results' `saved-runs/`.
Fleet hosts are Linux; a step stops itself at its deadline and on `fleet cancel` (SIGTERM), and
its `with` blocks tear down."""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from browser_namespace import NamespaceError, isolated
from gate_runner import fleet
from gate_runner.common import ROOT, GateError, head, run, tool
from gate_runner.local_run import prepare_snapshot
from gate_runner.snapshot import claimed_snapshot, install_node_packages

from . import SandboxError, connectors, keychain, seeds
from .accounts import api, session_token, text_at
from .stack import Service, Stack
from .walks import Export, Walk, digest

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from types import FrameType

    from .accounts import Account

# Relative to frontend/, where its playwright-core is installed.
DRIVER: Final = "scripts/sandbox/drive.ts"
# This tool's driver and every file of its own it imports: a walk lays them over an app's files
# at another commit, which may lack them (Sol r1, 1 Nov 2026; test_sandbox_driver.py).
DRIVER_FILES: Final = (DRIVER, "scripts/networkChange.mjs", "scripts/disposableTarget.mjs")
SUMMARY_FILE: Final = "summary.json"
WALK_RESULT_FILE: Final = "walk.json"
# Where a walk's exported Runs go in the job's results.
SAVED_RUNS: Final = "saved-runs"
# The connector built from the app's commit (`npm run build` in connector/).
CONNECTOR_ENTRY: Final = "connector/dist/cli/main.js"
EXPORT_SECONDS: Final = 300
# A step's outcomes that end it with exit 0.
SUCCEEDED: Final = frozenset({"passed", "up", "held"})


@dataclass(frozen=True, slots=True)
class WalkJob:
    """What a walk job's step was given: its walks, run in turn on one stack with one seed,
    and the app's commit."""

    walks: tuple[Walk, ...]
    recipe: seeds.SeedRecipe
    app_commit: str


class JobStopped(BaseException):
    """The step's deadline passed, or the fleet cancelled the job: unwind and tear down."""


def stop_job(signal_number: int, _frame: FrameType | None) -> None:
    raise JobStopped(signal.Signals(signal_number).name)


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
    the job's results don't keep)."""
    stop_at(deadline_minutes)
    started = time.monotonic()
    try:
        summary["outcome"] = body()
    except (SandboxError, GateError, JobStopped, NamespaceError) as error:
        summary["outcome"] = f"failed: {error}"
        print(f"\nSANDBOX FAILED: {error}", file=sys.stderr)
    except Exception as error:
        summary["outcome"] = f"failed unexpectedly: {type(error).__name__}: {error}"
        print(f"\nSANDBOX FAILED UNEXPECTEDLY: {type(error).__name__}: {error}", flush=True)
        raise
    finally:
        stop_at(0)
        summary["seconds"] = round(time.monotonic() - started)
        text = json.dumps(summary, indent=2)  # noqa: TID251 - the job runs on bare Python
        summary_file.write_text(text, encoding="utf-8")
    return 0 if summary["outcome"] in SUCCEEDED else 1


@contextlib.contextmanager
def prepared_app(app_commit: str, *, browser: bool) -> Iterator[Path]:
    """A snapshot slot holding the app's files at its commit, its packages installed (and the
    headless browser, for a walk), and this tool's walk driver among them (DRIVER_FILES), so the
    driver loads the app's own playwright-core."""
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


def seed_stack(
    stack: Stack, recipe: seeds.SeedRecipe, app_commit: str, seed_files: Path
) -> dict[str, object]:
    """The recipe's seed in the stack, restored or built, with the app stopped, and the job's
    own seed files in `seed_files`; what the summary says about it."""
    seeded = time.monotonic()
    key = seeds.snapshot_key(recipe, ROOT, app_commit, stack.files)
    snapshot = seeds.stored(recipe, key)
    if snapshot is not None:
        seeds.restore(stack, snapshot, seed_files)
    else:
        seeds.build(recipe, key, stack, git_objects(), seed_files)
    return {
        "recipe": recipe.name,
        "key": key,
        "restored": snapshot is not None,
        "seconds": round(time.monotonic() - seeded),
    }


def run_walk_job(job: WalkJob, deadline_minutes: int) -> int:
    """A walk job's step; 0 when every walk ran to its end and the stack went."""
    results = Path(os.environ["FLEET_OUT"])
    (results / "logs").mkdir(parents=True, exist_ok=True)
    summary = new_summary(job.app_commit)

    def body() -> str:
        started = time.monotonic()
        with prepared_app(job.app_commit, browser=True) as files:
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
        with paired(stack, seed_files / seeds.ACCOUNTS_FILE, people, Path(folder)):
            for walk in job.walks:
                record = walk_once(stack, seed_files, results, walk)
                if record["outcome"] == "passed" and walk.exports:
                    saved = exported(stack, seed_files, results, walk.exports)
                    record["exports"] = saved
                    if not all(each.get("file") for each in saved):
                        record["outcome"] = "failed"
                walked.append(record)
        return [str(each["name"]) for each in walked if each["outcome"] != "passed"]


@contextlib.contextmanager
def paired(
    stack: Stack, accounts_file: Path, people: tuple[str, ...], folder: Path
) -> Iterator[None]:
    """Each person's connector, built from the app's commit, paired and running on this host with
    the host's own Codex sign-in in the job's own keychain, while the walks run; then stopped,
    made to forget the stack, and its login link removed. No people: nothing."""
    if not people:
        yield
        return
    shutil.rmtree(stack.files / "connector" / "dist", ignore_errors=True)
    run([tool("npm"), "--prefix", "connector", "run", "build"], stack.files)
    command = [tool("node"), str(stack.files / CONNECTOR_ENTRY)]
    accounts = connectors.accounts_in(accounts_file)
    if unknown := [person for person in people if person not in accounts]:
        message = f"`connectors`: the seed made no {', '.join(unknown)}"
        raise SandboxError(message)
    logins = connectors.host_logins()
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
                connectors.prepared(connector, logins, connectors.HOST_CONFIGURATION)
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


def exported(
    stack: Stack, seed_files: Path, results: Path, exports: tuple[Export, ...]
) -> list[dict[str, str]]:
    """Each Run a walk recorded, detached and saved as a seed's example run into the results'
    saved-runs/ by `dmw-saved-run-export`, signed in as the seed's administrator; each one's
    file, or why it has none."""
    administrator = connectors.accounts_in(seed_files / seeds.ACCOUNTS_FILE)["administrator"]
    token = session_token(stack.origin, administrator)
    out = results / SAVED_RUNS
    out.mkdir(exist_ok=True)
    done: list[dict[str, str]] = []
    for export in exports:
        try:
            thread_id = export_one(stack, administrator, token, export, out)
            done.append({"title": export.title, "thread": thread_id, "file": export.file})
        except (SandboxError, subprocess.TimeoutExpired) as error:
            done.append({"title": export.title, "error": str(error)})
    return done


def export_one(stack: Stack, administrator: Account, token: str, export: Export, out: Path) -> str:
    """The export's Run detached and written to `out`; its thread ID."""
    thread_id = recorded_run(stack.origin, token, export)
    thread = api(stack.origin, "GET", f"/threads/{thread_id}", None, token)
    if text_at(thread, "facts", "state") == "live":
        api(stack.origin, "POST", f"/threads/{thread_id}/detach", {}, token)
    argv = [
        tool("uv"), "run", "--directory", "server", "dmw-saved-run-export",
        "--thread", thread_id, "--to", str(out / export.file),
        "--email", administrator.email, "--server", stack.origin, "--password-stdin",
    ]  # fmt: skip
    answer = subprocess.run(  # noqa: S603 - the app's own export command
        argv,
        cwd=stack.files,
        input=f"{administrator.password}\n",
        capture_output=True,
        text=True,
        timeout=EXPORT_SECONDS,
        check=False,
    )
    log = stack.logs / f"export-{export.file}.log"
    log.write_text(answer.stdout + answer.stderr, encoding="utf-8")
    if answer.returncode != 0:
        message = f"dmw-saved-run-export exited {answer.returncode}; see {log.name}"
        raise SandboxError(message)
    return thread_id


def recorded_run(origin: str, token: str, export: Export) -> str:
    """The newest Run of the export's project whose title matches it (ProjectBody and
    ThreadListing in schema/openapi.json)."""
    projects = listing(api(origin, "GET", "/projects", None, token))
    found = [project for project in projects if project.get("name") == export.project]
    if len(found) != 1:
        message = f"no one project named {export.project}"
        raise SandboxError(message)
    path = f"/projects/{found[0]['id']}/threads?limit=500"
    threads = listing(api(origin, "GET", path, None, token))
    matching = [each for each in threads if re.search(export.title, str(each.get("title") or ""))]
    if not matching:
        message = f"no Run in {export.project} has a title matching {export.title}"
        raise SandboxError(message)
    return str(max(matching, key=lambda thread: str(thread.get("created_at")))["thread_id"])


def listing(answer: object) -> list[dict[str, object]]:
    """An API answer that lists objects."""
    if not isinstance(answer, list):
        message = "the API's answer is not a list"
        raise SandboxError(message)
    return [each for each in answer if isinstance(each, dict)]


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
    walked_file = out / WALK_RESULT_FILE
    if walked_file.is_file():
        walked = json.loads(walked_file.read_text(encoding="utf-8"))
        record["segments"] = walked["segments"]
        # A walk that couldn't go on at all (no browser, or the browser gone) says why.
        if "failed" in walked:
            record["failed"] = walked["failed"]
    return record


def git_objects() -> Path:
    """The repository the fleet staged the job's git inputs into, RG_data's commit included:
    an object source for `just seed-rg` (gta_input.py reads GTA's pin from it the same way)."""
    common = [tool("git"), "rev-parse", "--path-format=absolute", "--git-common-dir"]
    return Path(run(common, ROOT, quiet=True).strip())
