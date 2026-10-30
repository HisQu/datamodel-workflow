"""Shared by the gate's setup tests: the repository's paths, a fixed gate run, an empty phase log
and a container watch that sees no death. The `gate` fixture is in this folder's conftest.py."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "gate.py"
SAMPLE_RUN_ID: Final = "dmw-gate-0000abcd"


def sample_run() -> object:
    """A fixed gate run for asserting names and labels."""
    return importlib.import_module("gate_runner.runs").GateRun(SAMPLE_RUN_ID, 1)


def phase_log() -> object:
    phases = importlib.import_module("gate_runner.phases")
    return phases.PhaseLog(SAMPLE_RUN_ID, "0000abc", phases.Scope.FULL)


class QuietWatch:
    """A container watch that starts no `docker events` and sees no death."""

    def __init__(self, _docker: str, _gate_run: object) -> None:
        self.death: str | None = None
        self.on_death: Callable[[str], None] = lambda _why: None

    def start(self) -> None:
        pass

    def observe_server(self, _root: Path) -> None:
        pass

    def stop(self) -> None:
        pass

    def summary(self) -> dict[str, object]:
        return {}
