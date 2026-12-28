# ruff: noqa: T201
"""A held stack: a job's one step on its fleet host, for walks driven from the asking PC through
a fleet forward (session.py).

It gets up as a walk job does: the databases, the seed restored or built, the app on the port the
session forwards. Then it listens on its control port, taken as the step began and forwarded too,
and serves until the session asks it to end there, `fleet cancel` (SIGTERM) or the hold's own
deadline. An answer on the control port is the session's proof that the stack serves, and brings
the seed's files: the fleet fetches a step's results only once the step has ended. Then everything
goes, the scratch folder too, and the fleet fetches the outputs, the server log among them; a
cancelled step's are released unfetched.

The job declares its databases (job.common), so what an abrupt end leaves of them the fleet
removes with the step."""

from __future__ import annotations

import contextlib
import json
import os
import socket
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol

from gate_runner.common import ROOT

from . import END, ENDING, SEED, SandboxError, seeds
from .job_body import (
    JobStopped,
    ignore_stops,
    new_summary,
    prepared_app,
    run_step,
    seed_stack,
    stop_at,
)
from .stack import HELD_READY_SECONDS, Stack

if TYPE_CHECKING:
    from collections.abc import Iterator

HELD_SUMMARY: Final = "held.json"
# How much of a request the held step reads, and how long it waits for one.
REQUEST_BYTES: Final = 256
REQUEST_SECONDS: Final = 5


@dataclass(frozen=True, slots=True)
class HeldJob:
    """What the step was given: the seed, the app's commit, the tool's (which it runs from), the
    forwarded web port, the forwarded port its session asks on, and how long it holds."""

    recipe: seeds.SeedRecipe
    app_commit: str
    tool_commit: str
    port: int
    control_port: int
    minutes: int


def run_held(job: HeldJob, up_minutes: int) -> int:
    """The step: up within `up_minutes`, then held for the job's own minutes from there."""
    results = Path(os.environ["FLEET_OUT"])
    (results / "logs").mkdir(parents=True, exist_ok=True)
    summary = new_summary(job.app_commit) | {"port": job.port}
    job_id = os.environ["FLEET_JOB"]
    labels = {"fleet.job": job_id}
    name = f"dmw-sandbox-held-{os.getpid()}"

    def body() -> str:
        started = time.monotonic()
        with (
            taken(job.control_port) as control,
            prepared_app(job.app_commit, job.tool_commit, browser=False) as files,
            # In the job's directory, which the fleet removes, also after a step killed outright.
            tempfile.TemporaryDirectory(prefix="held-", dir=ROOT.parent) as folder,
            Stack(files, Path(folder), results / "logs", name, labels, web_port=job.port) as stack,
        ):
            seed_files = Path(folder) / "seed"
            seed_files.mkdir()
            summary["seed"] = seed_stack(stack, job.recipe, job.app_commit, seed_files, held=True)
            stack.start_app(ready_seconds=HELD_READY_SECONDS)
            seed = {
                each: (seed_files / each).read_text(encoding="utf-8")
                for each in seeds.SEED_FILES
                if (seed_files / each).is_file()
            }
            summary["up_seconds"] = round(time.monotonic() - started)
            stop_at(job.minutes)
            held_since = time.monotonic()
            with control_requests(control, job_id, seed) as ended:
                print(f"HELD at {stack.origin} on this host", flush=True)
                summary["ended_by"] = held_until(ended)
            summary["held_seconds"] = round(time.monotonic() - held_since)
        return "held"

    return run_step(results / HELD_SUMMARY, summary, up_minutes, body)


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


def answer_request(
    connection: Replies, line: bytes, job_id: str, seed: dict[str, str], ended: threading.Event
) -> None:
    """One request, a line of the job's own id and a word: SEED is answered with one JSON line, the
    id and the seed's files by name; END sets `ended`, then is answered ENDING, so ENDING means the
    hold's end is set, and the end stands even if the answer can't be sent. Any other line, a stray
    connection's, gets no answer."""
    given, _, word = line.strip().partition(b" ")
    if given != job_id.encode():
        return
    if word == SEED:
        answer = json.dumps({"job": job_id, "seed": seed})  # noqa: TID251 - bare Python
        connection.sendall(answer.encode() + b"\n")
    elif word == END:
        ended.set()
        connection.sendall(ENDING)


def taken(port: int) -> socket.socket:
    """This host's 127.0.0.1:`port`, bound and not listening yet: a port another program has fails
    the step before it seeds, and until the stack serves a connection to it is refused."""
    control = socket.socket()
    if os.name == "posix":  # as socket.create_server: an earlier attempt's port may linger
        control.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        control.bind(("127.0.0.1", port))
    except OSError as error:
        control.close()
        message = f"this host's control port {port} is taken ({error}); ask for the stack again"
        raise SandboxError(message) from error
    return control


@contextlib.contextmanager
def control_requests(
    control: socket.socket, job_id: str, seed: dict[str, str]
) -> Iterator[threading.Event]:
    """While the block runs, the job's `control` port, which the session's control forward reaches,
    listens and answers each request (answer_request); the event is set once one asks the hold to
    end."""
    ended = threading.Event()
    control.listen()

    def serve() -> None:
        while not ended.is_set():
            try:
                connection, _ = control.accept()
            except OSError:  # the port closed: the hold has ended
                return
            with connection:
                connection.settimeout(REQUEST_SECONDS)
                try:
                    line = connection.makefile("rb").readline(REQUEST_BYTES)
                    answer_request(connection, line, job_id, seed, ended)
                except OSError:
                    continue

    threading.Thread(target=serve, name="control-requests", daemon=True).start()
    try:
        yield ended
    finally:
        # On Linux only a shutdown wakes the thread's `accept`; Windows refuses it on a listener.
        with contextlib.suppress(OSError):
            control.shutdown(socket.SHUT_RDWR)
        control.close()
