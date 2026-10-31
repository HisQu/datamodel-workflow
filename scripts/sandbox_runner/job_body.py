# ruff: noqa: T201
"""The sandbox's job steps on their fleet host, and what they share. A job runs this tool from
its own commit (the job's checkout) and tests the app at the walk's commit: the app's files and
installed packages in the host's snapshot slot (the gate's), the stack, its seed restored or
built. A walk job then drives its walk headless and writes `summary.json`, shots and logs into
the job's results (held.py holds a stack instead). Fleet hosts are Linux; a step stops itself at
its deadline and on `fleet cancel` (SIGTERM), and its `with` blocks tear down."""

from __future__ import annotations

import contextlib
import json
import os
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

from gate_runner import fleet
from gate_runner.common import ROOT, GateError, head, run
from gate_runner.snapshot import claimed_snapshot, install_node_packages, refresh_snapshot

from . import SandboxError, seeds
from .stack import Service, Stack, tool
from .walks import digest

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from types import FrameType

# Relative to frontend/, where its playwright-core is installed.
DRIVER: Final = "scripts/sandbox/drive.ts"
SUMMARY_FILE: Final = "summary.json"
WALK_RESULT_FILE: Final = "walk.json"
# A step's outcomes that end it with exit 0.
SUCCEEDED: Final = frozenset({"passed", "up", "held"})


@dataclass(frozen=True, slots=True)
class WalkJob:
    """What a walk job's step was given: the walk, its seed, and the app's commit."""

    name: str
    text: str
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
    summary is written on every exit; 0 for an outcome in SUCCEEDED."""
    stop_at(deadline_minutes)
    started = time.monotonic()
    try:
        summary["outcome"] = body()
    except (SandboxError, GateError, JobStopped) as error:
        summary["outcome"] = f"failed: {error}"
        print(f"\nSANDBOX FAILED: {error}", file=sys.stderr)
    finally:
        stop_at(0)
        summary["seconds"] = round(time.monotonic() - started)
        text = json.dumps(summary, indent=2)  # noqa: TID251 - the job runs on bare Python
        summary_file.write_text(text, encoding="utf-8")
    return 0 if summary["outcome"] in SUCCEEDED else 1


@contextlib.contextmanager
def prepared_app(app_commit: str, *, browser: bool) -> Iterator[Path]:
    """A snapshot slot holding the app's files at its commit, its packages installed (and the
    headless browser, for a walk), and this tool's walk driver among them, so the driver loads
    the app's own playwright-core."""
    with claimed_snapshot(fleet.HOST_SNAPSHOTS.expanduser()) as files:
        archive = subprocess.Popen(  # noqa: S603 - fixed git arguments
            [tool("git"), "archive", "--format=tar", app_commit], cwd=ROOT, stdout=subprocess.PIPE
        )
        refresh_snapshot(files, files.with_name(f"{files.name}-kept"), archive)
        driver = files / "frontend" / DRIVER
        driver.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "frontend" / DRIVER, driver)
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
    """A walk job's step; 0 when the walk ran to its end and the stack went."""
    results = Path(os.environ["FLEET_OUT"])
    (results / "logs").mkdir(parents=True, exist_ok=True)
    summary = new_summary(job.app_commit) | {"walk": {"name": job.name, "sha256": digest(job.text)}}

    def body() -> str:
        started = time.monotonic()
        with prepared_app(job.app_commit, browser=True) as files:
            summary["setup_seconds"] = round(time.monotonic() - started)
            return "passed" if walk_on_stack(files, results, job, summary) == 0 else "walk failed"

    return run_step(results / SUMMARY_FILE, summary, deadline_minutes, body)


def walk_on_stack(files: Path, results: Path, job: WalkJob, summary: dict[str, object]) -> int:
    """The stack with the walk's seed, then the walk; the driver's exit code. The stack's
    scratch (its configuration, data folder and the job's own seed files) goes with it."""
    labels = {"fleet.job": os.environ.get("FLEET_JOB", "none")}
    name = f"dmw-sandbox-{os.getpid()}"
    logs = results / "logs"
    with (
        tempfile.TemporaryDirectory(prefix="dmw-sandbox-") as folder,
        Stack(files, Path(folder), logs, name, labels) as stack,
    ):
        scratch = Path(folder)
        seed_files = scratch / "seed"
        seed_files.mkdir()
        summary["seed"] = seed_stack(stack, job.recipe, job.app_commit, seed_files)
        stack.start_app()
        walk = scratch / "walk.json"
        walk.write_text(job.text, encoding="utf-8")
        pages = seed_files / seeds.PAGES_FILE
        argv = [
            tool("node"), DRIVER, str(walk),
            "--origin", stack.origin,
            "--accounts", str(seed_files / seeds.ACCOUNTS_FILE),
            "--out", str(results),
            *(["--pages", str(pages)] if pages.is_file() else []),
        ]  # fmt: skip
        walked = time.monotonic()
        driver: Service | None = None
        try:
            driver = Service(argv, files / "frontend", dict(os.environ), logs / "drive.log")
            code = driver.wait()
        finally:
            if driver is not None:
                driver.stop()
        summary["walk_seconds"] = round(time.monotonic() - walked)
        walked_file = results / WALK_RESULT_FILE
        if walked_file.is_file():
            summary["segments"] = json.loads(walked_file.read_text(encoding="utf-8"))["segments"]
        return code


def git_objects() -> Path:
    """The repository the fleet staged the job's git inputs into, RG_data's commit included:
    an object source for `just seed-rg` (gta_input.py reads GTA's pin from it the same way)."""
    common = [tool("git"), "rev-parse", "--path-format=absolute", "--git-common-dir"]
    return Path(run(common, ROOT, quiet=True).strip())
