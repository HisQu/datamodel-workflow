# ruff: noqa: T201
"""The sandbox job on its fleet host: the tip's files and installed packages from the host's
snapshot slot (the gate's), the stack, its seed restored or built, the walk driven headless,
and `summary.json`, shots and logs into the job's results. Fleet hosts are Linux; the job stops
itself at its deadline and on `fleet cancel` (SIGTERM), and its `with` blocks tear down."""

from __future__ import annotations

import json
import os
import signal
import socket
import sys
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final

from gate_runner import fleet
from gate_runner.common import ROOT, GateError, head, run
from gate_runner.local_run import prepare_snapshot
from gate_runner.snapshot import claimed_snapshot, install_node_packages

from . import SandboxError, seeds
from .stack import Service, Stack, tool
from .walks import digest

if TYPE_CHECKING:
    from types import FrameType

DRIVER: Final = "scripts/sandbox/drive.ts"
SUMMARY_FILE: Final = "summary.json"
WALK_RESULT_FILE: Final = "walk.json"


class JobStopped(BaseException):
    """The job's deadline passed, or the fleet cancelled it: unwind and tear down."""


def stop_job(signal_number: int, _frame: FrameType | None) -> None:
    raise JobStopped(signal.Signals(signal_number).name)


def stop_at(deadline_minutes: int) -> None:
    """From now on, `fleet cancel` (SIGTERM) and the deadline (SIGALRM) unwind the job;
    0 minutes lifts the deadline."""
    if sys.platform == "win32":
        message = "the sandbox job runs on the fleet's Linux hosts"
        raise SandboxError(message)
    else:  # noqa: RET506 - mypy checks each platform's branch only where it runs
        signal.signal(signal.SIGTERM, stop_job)
        signal.signal(signal.SIGALRM, stop_job)
        signal.alarm(deadline_minutes * 60)


def run_job(walk_name: str, walk_text: str, seed_name: str, deadline_minutes: int) -> int:
    """The job's step; 0 when the walk ran to its end and the stack went."""
    stop_at(deadline_minutes)
    results = Path(os.environ["FLEET_OUT"])
    logs, started = results / "logs", time.monotonic()
    logs.mkdir(parents=True, exist_ok=True)
    commit = head(short=False)
    summary: dict[str, object] = {
        "commit": commit,
        "host": socket.gethostname(),
        "job": os.environ.get("FLEET_JOB", ""),
        "walk": {"name": walk_name, "sha256": digest(walk_text)},
        "outcome": "interrupted",
    }
    recipe = seeds.RECIPES[seed_name]
    try:
        with claimed_snapshot(fleet.HOST_SNAPSHOTS.expanduser()) as files:
            prepare_snapshot(files, commit)
            run([tool("uv"), "sync", "--directory", "server", "--locked"], files)
            install_node_packages(files)
            run([tool("just"), "check-browser"], files)
            summary["setup_seconds"] = round(time.monotonic() - started)
            code = walk_on_stack(files, results, walk_text, recipe, summary)
    except (SandboxError, GateError, JobStopped) as error:
        summary["outcome"] = f"failed: {error}"
        print(f"\nSANDBOX FAILED: {error}", file=sys.stderr)
        return 1
    else:
        summary["outcome"] = "passed" if code == 0 else "walk failed"
        return code
    finally:
        stop_at(0)
        summary["seconds"] = round(time.monotonic() - started)
        text = json.dumps(summary, indent=2)  # noqa: TID251 - the job runs on bare Python
        (results / SUMMARY_FILE).write_text(text, encoding="utf-8")


def walk_on_stack(
    files: Path, results: Path, walk_text: str, recipe: seeds.SeedRecipe, summary: dict[str, object]
) -> int:
    """The stack with the recipe's seed, then the walk; the driver's exit code. The stack's
    scratch (its configuration and data folder) goes with it."""
    labels = {"fleet.job": os.environ.get("FLEET_JOB", "none")}
    name = f"dmw-sandbox-{os.getpid()}"
    logs = results / "logs"
    with (
        tempfile.TemporaryDirectory(prefix="dmw-sandbox-") as folder,
        Stack(files, Path(folder), logs, name, labels) as stack,
    ):
        scratch = Path(folder)
        seeded = time.monotonic()
        key = seeds.snapshot_key(recipe, ROOT, files)
        snapshot = seeds.stored(recipe, key)
        restored = snapshot is not None
        if snapshot is not None:
            seeds.restore(stack, snapshot)
        else:
            stack.start_app()
            snapshot = seeds.build(recipe, key, stack, git_objects(), logs / "seed.log")
        stack.start_app()
        summary["seed"] = {
            "recipe": recipe.name,
            "key": key,
            "restored": restored,
            "seconds": round(time.monotonic() - seeded),
        }
        walk = scratch / "walk.json"
        walk.write_text(walk_text, encoding="utf-8")
        walked = time.monotonic()
        driver = Service(
            [
                tool("node"), DRIVER, str(walk),
                "--origin", stack.origin,
                "--accounts", str(snapshot.accounts_file),
                "--out", str(results),
            ],
            files / "frontend",
            dict(os.environ),
            logs / "drive.log",
        )  # fmt: skip
        try:
            code = driver.wait()
        finally:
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
