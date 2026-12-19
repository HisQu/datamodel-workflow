"""What a gate did, phase by phase: when each started and ended, the CPU seconds of the
processes it ran, and whether it passed or failed. The gate
writes the log with its containers' samples (watch.py) and its JUnit report to its results:
the fleet job's results, or the snapshot slot's `.results` folder for a gate run here."""

from __future__ import annotations

import contextlib
import json
import platform
import shutil
import time
from dataclasses import dataclass, field, fields
from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from .outcomes import NEAR_LIMIT_PREFIX, near_limit

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from process_tree import ProcessTree

PHASES_FILE: Final = "gate-phases.json"
OUTCOMES_FILE: Final = "gate-outcomes.xml"
LOG_FORMAT: Final = "dmw-gate-phases/2"
NEAR_LIMIT_FIELD: Final = "near_limit"  # the tests that passed near their limit (outcomes.py)
"""2: one lane a run, so a phase no longer names the branch it ran on."""


class Scope(StrEnum):
    """What a passed gate job ran: one lane of the gate (plan.py)."""

    FULL = "full"
    """The whole server suite but the exchange test, in one job: a server unit without a shard."""
    SHARD = "shard"
    """One declared shard of the server suite (shards.SHARDS)."""
    SELECTED_SERVER = "selected-server"
    """Only the named or mirrored server test paths."""
    STATIC_ONLY = "static-only"
    """Only the database-free checks (the static lane)."""
    PACKAGED = "packaged"
    """The installed connector, built, paired and running a library tool."""
    VISIBLE_IDS = "visible-ids"
    """The main pages, headless, without raw IDs beyond their baseline."""
    PROOF = "proof"
    """A package's named tests on the unchanged code: red as expected, each on its own."""
    TRAY = "tray"
    """The connector's tray, its Rust tests and lints."""


class PhaseStatus(StrEnum):
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"


@dataclass(slots=True)
class Phase:
    name: str
    started_at: str
    status: PhaseStatus = PhaseStatus.RUNNING
    ended_at: str | None = None
    wall_seconds: float | None = None
    cpu_seconds: float | None = None
    """The process trees it ran (`run(..., phase=)`), together; None if it ran none, or one
    could not be measured. Containers count apart (watch.py)."""
    exit_code: int | None = None
    """The exit code of the last process tree it ran; None before one ended."""
    _trees: list[ProcessTree] = field(default_factory=list, repr=False)
    _measured: bool = field(default=True, repr=False)
    _stopped: bool = field(default=False, repr=False)

    def attach(self, tree: ProcessTree) -> None:
        self._trees.append(tree)
        if self._stopped:
            tree.stop()

    def ended(self, tree: ProcessTree) -> None:
        self._trees.remove(tree)
        self.exit_code = tree.process.returncode
        self._measured = self._measured and tree.cpu_seconds is not None
        if self._measured and tree.cpu_seconds is not None:
            self.cpu_seconds = (self.cpu_seconds or 0.0) + tree.cpu_seconds
        else:
            self.cpu_seconds = None

    def stop(self) -> None:
        """Stop what the phase runs, now and from now on."""
        self._stopped = True
        for tree in list(self._trees):
            tree.stop()

    def record(self) -> dict[str, object]:
        return {item.name: getattr(self, item.name) for item in fields(self) if item.name[0] != "_"}


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class PhaseLog:
    """The phases of one gate run, one after another."""

    def __init__(self, run_id: str, commit: str, scope: Scope) -> None:
        self.run_id, self.commit, self.scope = run_id, commit, scope
        self.started_at = now()
        self.phases: list[Phase] = []
        self.containers: dict[str, object] = {}
        self._stopping = False

    def stop(self) -> None:
        """Stop what every phase runs; a phase begun from now on fails before it runs anything.
        A phase is listed before it looks, so one begun meanwhile is stopped either way."""
        self._stopping = True
        for phase in list(self.phases):
            phase.stop()

    def _refuse_if_stopping(self, name: str) -> None:
        if self._stopping:
            message = f"{name} not started: the run is stopping"
            raise InterruptedError(message)

    @contextlib.contextmanager
    def phase(self, name: str) -> Iterator[Phase]:
        phase = Phase(name=name, started_at=now())
        self.phases.append(phase)
        started = time.monotonic()
        try:
            self._refuse_if_stopping(name)
            yield phase
        except BaseException:
            phase.status = PhaseStatus.FAILED
            raise
        else:
            phase.status = PhaseStatus.PASSED
        finally:
            phase.ended_at, phase.wall_seconds = now(), round(time.monotonic() - started, 3)
            if phase.cpu_seconds is not None:
                phase.cpu_seconds = round(phase.cpu_seconds, 3)

    def write(self, results: Path, outcomes: Path | None, failure: str | None) -> None:
        """The log as JSON, and the JUnit report beside it if the server tests wrote one; each
        test that passed near its limit is named in the log (NEAR_LIMIT_FIELD, which the waiter
        reads) and in the gate's output."""
        results.mkdir(parents=True, exist_ok=True)
        host = platform.node()
        near = near_limit(outcomes, host) if outcomes is not None else []
        log = {
            "format": LOG_FORMAT,
            "run_id": self.run_id,
            "commit": self.commit,
            "scope": self.scope.value,
            "host": host,
            "started_at": self.started_at,
            "ended_at": now(),
            "outcome": "failed" if failure else "passed",
            "failure": failure,
            "phases": [phase.record() for phase in self.phases],
            "containers": self.containers,
            NEAR_LIMIT_FIELD: near,
        }
        # The gate runs on bare Python, without the server's dmw.kernel.json_forms (Q-133).
        text = json.dumps(log, indent=2)  # noqa: TID251
        (results / PHASES_FILE).write_text(text + "\n", encoding="utf-8")
        if outcomes is not None and outcomes.is_file():
            shutil.copyfile(outcomes, results / OUTCOMES_FILE)
        for line in near:
            print(f"{NEAR_LIMIT_PREFIX}{line}", flush=True)  # noqa: T201 - the gate's output
