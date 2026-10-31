"""What a gate did, phase by phase: when each started and ended, the CPU seconds of the
processes it ran, and whether it passed or failed. The gate
writes the log with its containers' samples (watch.py) and its JUnit report to its results:
the fleet job's results, or the snapshot slot's `.results` folder for a gate run here."""

from __future__ import annotations

import contextlib
import json
import platform
import shutil
import threading
import time
from dataclasses import dataclass, field, fields
from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from .process_tree import ProcessTree

PHASES_FILE: Final = "gate-phases.json"
OUTCOMES_FILE: Final = "gate-outcomes.xml"
LOG_FORMAT: Final = "dmw-gate-phases/1"


class Scope(StrEnum):
    """What a passed gate ran."""

    FULL = "full"
    """The server suite against the databases and the exchange stack, and every static check
    beside it."""
    WITHOUT_EXCHANGE = "without-exchange"
    """As `full`, but without the exchange test (`--only-mongo`)."""
    SELECTED_SERVER = "selected-server"
    """Only the named server test paths (`--tests`)."""
    STATIC_ONLY = "static-only"
    """Only the database-free checks (the `linux` lane, plan.py)."""


class PhaseStatus(StrEnum):
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"


@dataclass(slots=True)
class Phase:
    name: str
    branch: str
    """`main`, or `static` for the checks that run beside the server tests."""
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
    """The phases of one gate run, from the main thread and the static checks' thread."""

    def __init__(self, run_id: str, commit: str, scope: Scope) -> None:
        self.run_id, self.commit, self.scope = run_id, commit, scope
        self.started_at = now()
        self.phases: list[Phase] = []
        self.containers: dict[str, object] = {}
        self.stopped: str | None = None
        self._lock = threading.Lock()

    def stop_main(self, reason: str) -> None:
        """Stop every running main phase and any that start later."""
        with self._lock:
            self.stopped = reason
            for phase in self.phases:
                if phase.branch == "main" and phase.status == PhaseStatus.RUNNING:
                    phase.stop()

    @contextlib.contextmanager
    def phase(self, name: str, branch: str = "main") -> Iterator[Phase]:
        phase = Phase(name=name, branch=branch, started_at=now())
        with self._lock:
            self.phases.append(phase)
            if branch == "main" and self.stopped is not None:
                phase.stop()
        started = time.monotonic()
        try:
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
        """The log as JSON, and the JUnit report beside it if the server tests wrote one."""
        results.mkdir(parents=True, exist_ok=True)
        log = {
            "format": LOG_FORMAT,
            "run_id": self.run_id,
            "commit": self.commit,
            "scope": self.scope.value,
            "host": platform.node(),
            "started_at": self.started_at,
            "ended_at": now(),
            "outcome": "failed" if failure else "passed",
            "failure": failure,
            "phases": [phase.record() for phase in self.phases],
            "containers": self.containers,
        }
        # The gate runs on bare Python, without the server's dmw.kernel.json_forms (Q-133).
        text = json.dumps(log, indent=2)  # noqa: TID251
        (results / PHASES_FILE).write_text(text + "\n", encoding="utf-8")
        if outcomes is not None and outcomes.is_file():
            shutil.copyfile(outcomes, results / OUTCOMES_FILE)
