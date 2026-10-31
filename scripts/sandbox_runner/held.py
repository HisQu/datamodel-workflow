# ruff: noqa: T201
"""A held stack: a job's two steps on its fleet host, for walks driven from the asking PC
through a fleet forward (session.py). The job holds its host between the steps.

- `up`: the databases, the seed restored or built, the app started once to check it answers,
  then stopped. The seed files go into the job's results, which the session fetches when the
  step ends; the databases, the data folder and the configuration stay for the next step, in
  the host's cache under the job's id.
- `hold`: the app again, on those databases, its web origin on the port the session forwards,
  until `fleet cancel` (SIGTERM) or the step's deadline. Then everything goes, the folder too.

A step that fails removes what the job made."""

from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from . import SandboxError, seeds
from .job_body import JobStopped, new_summary, prepared_app, run_step, seed_stack
from .stack import Stack

HELD_CACHE: Final = Path("~/fleet/cache/dmw-sandbox/held")
STATE_FILE: Final = "held.json"
UP_SUMMARY: Final = "up.json"
HOLD_SUMMARY: Final = "hold.json"
# A held folder whose job ended without its teardown (a host lost mid-job) goes after this.
ABANDONED_HOURS: Final = 24


@dataclass(frozen=True, slots=True)
class HeldJob:
    """What both steps were given: the seed, the app's commit, and the forwarded port."""

    recipe: seeds.SeedRecipe
    app_commit: str
    port: int


def held_folder() -> Path:
    job = os.environ["FLEET_JOB"].replace("/", "-")
    return HELD_CACHE.expanduser() / job


def labels() -> dict[str, str]:
    return {"fleet.job": os.environ["FLEET_JOB"]}


def remove_abandoned() -> None:
    cache = HELD_CACHE.expanduser()
    if not cache.is_dir():
        return
    for folder in cache.iterdir():
        if time.time() - folder.stat().st_mtime > ABANDONED_HOURS * 3600:
            shutil.rmtree(folder, ignore_errors=True)


def run_up(job: HeldJob, deadline_minutes: int) -> int:
    results = Path(os.environ["FLEET_OUT"])
    (results / "logs").mkdir(parents=True, exist_ok=True)
    summary = new_summary(job.app_commit) | {"port": job.port}

    def body() -> str:
        remove_abandoned()
        folder = held_folder()
        seed_files = folder / "seed"
        seed_files.mkdir(parents=True)
        name = f"dmw-sandbox-held-{os.getpid()}"
        try:
            with (
                prepared_app(job.app_commit, browser=False) as files,
                Stack(files, folder, results / "logs", name, labels(), web_port=job.port) as stack,
            ):
                summary["seed"] = seed_stack(stack, job.recipe, job.app_commit, seed_files)
                stack.start_app()
                stack.stop_app()
                for seed_file in seeds.SEED_FILES:
                    if (seed_files / seed_file).is_file():
                        shutil.copyfile(seed_files / seed_file, results / seed_file)
                state = {"stack": name, "mongo_url": stack.mongo_url}
                (folder / STATE_FILE).write_text(json.dumps(state), encoding="utf-8")  # noqa: TID251
                stack.keep_databases()
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        return "up"

    return run_step(results / UP_SUMMARY, summary, deadline_minutes, body)


def run_hold(job: HeldJob, deadline_minutes: int) -> int:
    results = Path(os.environ["FLEET_OUT"])
    (results / "logs").mkdir(parents=True, exist_ok=True)
    summary = new_summary(job.app_commit) | {"port": job.port}

    def body() -> str:
        folder = held_folder()
        try:
            state = json.loads((folder / STATE_FILE).read_text(encoding="utf-8"))
        except OSError as error:
            message = f"the up step left no held stack in {folder}"
            raise SandboxError(message) from error
        try:
            with (
                prepared_app(job.app_commit, browser=False) as files,
                Stack(
                    files,
                    folder,
                    results / "logs",
                    str(state["stack"]),
                    labels(),
                    web_port=job.port,
                    started_url=str(state["mongo_url"]),
                ) as stack,
            ):
                stack.start_app()
                print(f"HELD at {stack.origin} on this host", flush=True)
                held_since = time.monotonic()
                try:
                    while True:
                        time.sleep(60)  # a signal ends the sleep with JobStopped
                except JobStopped as stopped:
                    summary["held_seconds"] = round(time.monotonic() - held_since)
                    summary["ended_by"] = str(stopped)
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        return "held"

    return run_step(results / HOLD_SUMMARY, summary, deadline_minutes, body)
