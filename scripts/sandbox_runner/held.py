# ruff: noqa: T201
"""A held stack: a job's two steps on its fleet host, for walks driven from the asking PC
through a fleet forward (session.py). The job holds its host between the steps.

- `up`: the databases, the seed restored or built, the app started once to check it answers,
  then stopped. The seed files go into the job's results, which the session fetches when the
  step ends; the databases, the data folder and the configuration stay for the next step, in
  the job's own directory beside its checkout.
- `hold`: the app again, on those databases, its web origin on the port the session forwards,
  until `fleet cancel` (SIGTERM) or the step's deadline. Then everything goes, the folder too.

A step that fails removes what the job made. A job stopped between its steps leaves nothing
either: the fleet removes the job's directory and sweeps its labelled containers once the job no
longer holds the host."""

from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from gate_runner.common import ROOT

from . import SandboxError, seeds
from .job_body import JobStopped, new_summary, prepared_app, run_step, seed_stack
from .stack import Stack

# Beside the job's checkout, in the job's directory, which its later steps share and the fleet
# removes once the job has ended.
HELD_FOLDER: Final = ROOT.parent / "held"
STATE_FILE: Final = "held.json"
UP_SUMMARY: Final = "up.json"
HOLD_SUMMARY: Final = "hold.json"


@dataclass(frozen=True, slots=True)
class HeldJob:
    """What both steps were given: the seed, the app's commit, and the forwarded port."""

    recipe: seeds.SeedRecipe
    app_commit: str
    port: int


def labels() -> dict[str, str]:
    return {"fleet.job": os.environ["FLEET_JOB"]}


def run_up(job: HeldJob, deadline_minutes: int) -> int:
    results = Path(os.environ["FLEET_OUT"])
    (results / "logs").mkdir(parents=True, exist_ok=True)
    summary = new_summary(job.app_commit) | {"port": job.port}

    def body() -> str:
        folder = HELD_FOLDER
        # An earlier attempt of this step on this host, killed outright, may have left one.
        shutil.rmtree(folder, ignore_errors=True)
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
        folder = HELD_FOLDER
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
