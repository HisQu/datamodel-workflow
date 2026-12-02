"""Shared by the gate's setup tests: the repository's paths, a fixed gate run, an empty phase log
and a container watch that sees no death. The `gate` fixture is in this folder's conftest.py."""

from __future__ import annotations

import importlib
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "gate.py"
SAMPLE_RUN_ID: Final = "dmw-gate-0000abcd"
FICTIONAL_COMMIT: Final = "0123456789abcdef0123456789abcdef01234567"


def sample_run() -> object:
    """A fixed gate run for asserting names and labels."""
    return importlib.import_module("gate_runner.runs").GateRun(SAMPLE_RUN_ID, 1)


class Unit(Protocol):
    """What these tests read of gate_runner/plan.py's GateUnit: the gate runs on bare Python,
    outside the server's types, so its classes reach the tests only at run time."""

    revision: str
    lane: str
    stages: frozenset[str]
    tests: tuple[str, ...]
    workers: int | None
    shard: str
    ignores: tuple[str, ...]

    @property
    def label(self) -> str: ...

    def to_json(self) -> str: ...


def gate_unit(lane: str = "server", stages: Iterable[str] | None = None, **options: object) -> Unit:
    """A unit (gate_runner/plan.py) at a fictional commit: the lane's stages unless named."""
    plan = importlib.import_module("gate_runner.plan")
    chosen = plan.LANES[lane].stages if stages is None else {plan.Stage(name) for name in stages}
    if isinstance(purpose := options.get("purpose"), str):
        options["purpose"] = plan.Purpose(purpose)
    unit: Unit = plan.GateUnit(FICTIONAL_COMMIT, lane, frozenset(chosen), **options)
    return unit


def found(
    at_tip: set[str] | None = None,
    focused: tuple[str, ...] = (),
    *,
    packaged: bool = False,
    tray: bool = False,
    server_tests: frozenset[str] = frozenset(),
) -> SimpleNamespace:
    """What levels.classify found that the planner reads."""
    return SimpleNamespace(
        stages_at_tip=at_tip or set(),
        focused_tests=focused,
        packaged_in_full_gate=packaged,
        tray_in_full_gate=tray,
        server_tests=server_tests,
    )


def lanes(units: tuple[Unit, ...]) -> list[tuple[str, set[str], tuple[str, ...]]]:
    """Each unit's label, stages and named tests, in order."""
    return [(unit.label, {str(stage) for stage in unit.stages}, unit.tests) for unit in units]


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
