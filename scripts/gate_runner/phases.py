# ruff: noqa: T201
"""What a gate did, phase by phase: when each started and ended, the CPU seconds of the
processes it ran, and whether it passed, failed or reused an earlier pass (reuse.py). The gate
writes the log with its containers' samples (watch.py) and its JUnit report to its results:
the fleet job's results, or the snapshot slot's `.results` folder for a gate run here."""

from __future__ import annotations

import contextlib
import json
import platform
import shutil
import threading
import time
from dataclasses import asdict, dataclass, field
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
    """What a passed gate proves. Only `full` is evidence for a push."""

    FULL = "full"
    """The server suite against the databases, and every static check beside it."""
    SELECTED_SERVER = "selected-server"
    """Only the named server test paths (`--tests`)."""
    STATIC_ONLY = "static-only"
    """Only the database-free checks (`--static-only`)."""


class PhaseStatus(StrEnum):
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    REUSED = "reused"


@dataclass(slots=True)
class Phase:
    name: str
    branch: str
    """`main`, or `static` for the checks that run beside the server tests."""
    started_at: str
    status: PhaseStatus = PhaseStatus.RUNNING
    ended_at: str | None = None
    wall_seconds: float | None = None
    cpu_seconds: float | None = 0.0
    """The process trees it ran, together; None once one could not be measured."""
    reused: dict[str, str] | None = None
    """The earlier pass it stands on: its run, commit and key (reuse.py)."""
    _trees: list[ProcessTree] = field(default_factory=list, repr=False)

    def attach(self, tree: ProcessTree) -> None:
        self._trees.append(tree)

    def ended(self, tree: ProcessTree) -> None:
        self._trees.remove(tree)
        if self.cpu_seconds is not None:
            self.cpu_seconds = (
                None if tree.cpu_seconds is None else self.cpu_seconds + tree.cpu_seconds
            )

    def stop(self) -> None:
        """Stop what the phase runs now."""
        for tree in list(self._trees):
            tree.stop()

    def record(self) -> dict[str, object]:
        record = asdict(self)
        del record["_trees"]
        return record


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class PhaseLog:
    """The phases of one gate run, from the main thread and the static checks' thread."""

    def __init__(self, run_id: str, commit: str, scope: Scope) -> None:
        self.run_id, self.commit, self.scope = run_id, commit, scope
        self.started_at = now()
        self.phases: list[Phase] = []
        self.containers: dict[str, object] = {}
        self._lock = threading.Lock()

    @contextlib.contextmanager
    def phase(self, name: str, branch: str = "main") -> Iterator[Phase]:
        phase = Phase(name=name, branch=branch, started_at=now())
        with self._lock:
            self.phases.append(phase)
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

    def reused(self, name: str, branch: str, earlier: dict[str, str]) -> None:
        at = now()
        phase = Phase(
            name=name,
            branch=branch,
            started_at=at,
            status=PhaseStatus.REUSED,
            ended_at=at,
            wall_seconds=0.0,
            cpu_seconds=None,
            reused=earlier,
        )
        with self._lock:
            self.phases.append(phase)

    def reused_phases(self) -> list[Phase]:
        return [phase for phase in self.phases if phase.status is PhaseStatus.REUSED]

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

    def print_table(self) -> None:
        print("\nGate phases (wall s, process-tree CPU s; Docker's containers apart):", flush=True)
        for phase in self.phases:
            cpu = "-" if phase.cpu_seconds is None else f"{phase.cpu_seconds:.1f}"
            wall = "-" if phase.wall_seconds is None else f"{phase.wall_seconds:.1f}"
            print(
                f"  {phase.branch:6} {phase.name:34} {phase.status:7} {wall:>8} {cpu:>8}",
                flush=True,
            )
