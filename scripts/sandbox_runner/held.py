# ruff: noqa: T201
"""A held stack: a job's two steps on its fleet host, for walks driven from the asking PC
through a fleet forward (session.py). The job holds its host between the steps.

- `up`: the databases, the seed restored or built, the app started once to check it answers,
  then stopped. The seed files go into the job's results, which the session fetches when the
  step ends; the databases, the data folder and the configuration stay for the next step, in
  the job's own directory beside its checkout.
- `hold`: the app again, on those databases, its web origin on the port the session forwards,
  until the session asks it to end (`end_requests`, on the control port it forwards too),
  `fleet cancel` (SIGTERM) or the step's deadline. Then everything goes, the folder too. A hold
  that ends itself has its outputs fetched by the fleet, its server log among them; a cancelled
  step's are released unfetched.

A step that fails removes what the job made. A job stopped between its steps leaves nothing
either: the fleet removes the job's directory and sweeps its labelled containers once the job no
longer holds the host."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import socket
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol

from gate_runner.common import ROOT

from . import ENDING, SandboxError, seeds
from .job_body import (
    JobStopped,
    configure_provenance,
    ignore_stops,
    new_summary,
    prepared_app,
    run_step,
    seed_stack,
)
from .stack import HELD_READY_SECONDS, Stack

if TYPE_CHECKING:
    from collections.abc import Iterator

# Beside the job's checkout, in the job's directory, which its later steps share and the fleet
# removes once the job has ended.
HELD_FOLDER: Final = ROOT.parent / "held"
STATE_FILE: Final = "held.json"
UP_SUMMARY: Final = "up.json"
HOLD_SUMMARY: Final = "hold.json"
# How much of a request to end the hold step reads, and how long it waits for one.
REQUEST_BYTES: Final = 256
REQUEST_SECONDS: Final = 5


@dataclass(frozen=True, slots=True)
class HeldJob:
    """What both steps were given: the seed, the app's commit, the tool's (which they run from),
    the forwarded web port, and the forwarded port the session asks the hold to end on."""

    recipe: seeds.SeedRecipe
    app_commit: str
    tool_commit: str
    port: int
    control_port: int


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
                prepared_app(job.app_commit, job.tool_commit, browser=False) as files,
                Stack(files, folder, results / "logs", name, labels(), web_port=job.port) as stack,
            ):
                summary["seed"] = seed_stack(
                    stack, job.recipe, job.app_commit, seed_files, held=True
                )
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
                prepared_app(job.app_commit, job.tool_commit, browser=False) as files,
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
                mapping = configure_provenance(stack, job.recipe)
                summary["provenance_mapping"] = None if mapping is None else mapping.identity
                stack.start_app(ready_seconds=HELD_READY_SECONDS)
                held_since = time.monotonic()
                with end_requests(job.control_port, os.environ["FLEET_JOB"]) as ended:
                    print(f"HELD at {stack.origin} on this host", flush=True)
                    summary["ended_by"] = held_until(ended)
                summary["held_seconds"] = round(time.monotonic() - held_since)
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        return "held"

    return run_step(results / HOLD_SUMMARY, summary, deadline_minutes, body)


def held_until(ended: threading.Event) -> str:
    """Hold until the session's request to end (`ended`), `fleet cancel` (SIGTERM) or the
    deadline (SIGALRM); what ended it. Either way it is the step's first stop: from here no later
    signal cuts the teardown, so the server log runs to its end (job_body.stop_job)."""
    try:
        while not ended.wait(60):  # a signal ends the wait with JobStopped
            pass
    except JobStopped as stopped:
        return str(stopped)
    ignore_stops()
    return "down"


class Replies(Protocol):
    """Where an answer to a request goes: the request's connection."""

    def sendall(self, data: bytes, /) -> None: ...


def answer_request(connection: Replies, line: bytes, token: str, ended: threading.Event) -> None:
    """One request to end the hold: a line naming the job (`token`) sets `ended`, then is
    answered ENDING, so ENDING means the hold's end is set; the end stands even if the answer
    can't be sent. Any other line gets no answer."""
    if line.strip() == token.encode():
        ended.set()
        connection.sendall(ENDING)


@contextlib.contextmanager
def end_requests(port: int, token: str) -> Iterator[threading.Event]:
    """While the block runs, a listener on this host's 127.0.0.1:`port`, which the session's
    control forward reaches: a connection that sends `token` (the job's id) and a newline is
    answered ENDING and sets the event; any other is closed unanswered. A port that can't be bound
    leaves the event unset: the hold then ends by `fleet cancel` or its deadline, as before."""
    ended = threading.Event()
    try:
        listener = socket.create_server(("127.0.0.1", port))
    except OSError as error:
        print(f"No end requests on port {port} ({error}): `down` cancels this job.", flush=True)
        yield ended
        return

    def serve() -> None:
        while not ended.is_set():
            try:
                connection, _ = listener.accept()
            except OSError:  # the listener closed: the hold has ended
                return
            with connection:
                connection.settimeout(REQUEST_SECONDS)
                try:
                    line = connection.makefile("rb").readline(REQUEST_BYTES)
                    answer_request(connection, line, token, ended)
                except OSError:
                    continue

    threading.Thread(target=serve, name="end-requests", daemon=True).start()
    try:
        yield ended
    finally:
        # On Linux only a shutdown wakes the thread's `accept`; Windows refuses it on a listener.
        with contextlib.suppress(OSError):
            listener.shutdown(socket.SHUT_RDWR)
        listener.close()
