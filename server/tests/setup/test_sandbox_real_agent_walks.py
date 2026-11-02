"""Walks with a real agent (scripts/sandbox_runner/walks.py `connectors`, `minutes`): their job
runs where the fleet account's Codex is signed in, checks that first, and waits as long as the
agent's turns take."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

sandbox_runner: ModuleType = importlib.import_module("sandbox_runner")
job: ModuleType = importlib.import_module("sandbox_runner.job")
walks: ModuleType = importlib.import_module("sandbox_runner.walks")

SOURCES: Final = job.Sources(Path(), "a" * 40, "a" * 40, None)
SEGMENTS: Final = [{"as": "administrator", "actions": [{"goto": "/threads"}]}]


def walk(**fields: object) -> object:
    return walks.Walk(name="w", seed="rg-texts", text="{}", **fields)


# Spec: the orchestrator, 2 Nov 2026, after Johannes ("the setup jobs themselves should take care
# of that"): a real-agent job is pinned to the host where the fleet account's Codex sign-in lives,
# says so as its pin's reason, checks the sign-in there as its first step and keeps the host for
# its walks right after; without a host named it is refused before anything is submitted. Other
# walks go wherever their kind fits.
def test_a_walk_with_a_real_agent_runs_where_codex_is_signed_in_and_checks_first() -> None:
    with_agent = job.spec([walk(connectors=("administrator",))], SOURCES, None, "signed-in-host")
    without = job.spec([walk()], SOURCES, None, "signed-in-host")

    assert with_agent["requires"]["hosts"] == ["signed-in-host"]
    assert "Codex sign-in" in with_agent["pin_reason"]
    assert with_agent["steps"][0] == job.SIGN_IN_PROBE
    assert len(with_agent["steps"]) == len(without["steps"]) + 1
    assert with_agent["hold_between_steps"] is True
    assert "hosts" not in without["requires"]
    assert "pin_reason" not in without
    with pytest.raises(sandbox_runner.SandboxError, match="--on"):
        job.spec([walk(connectors=("administrator",))], SOURCES, None)


# Spec: walks.py `minutes`: a walk's job waits as long as its walks may take, within a held
# stack's longest hold; a walk without minutes keeps the deadline it always had.
def test_the_job_waits_as_long_as_its_walks_may_take() -> None:
    plain = job.spec([walk()], SOURCES, None)
    agent_turns = job.spec([walk(minutes=40), walk(minutes=25)], SOURCES, None)
    too_long = job.spec([walk(minutes=70), walk(minutes=60)], SOURCES, None)

    def deadline(spec: dict[str, list[list[str]]]) -> int:
        argv = spec["steps"][0]
        return int(argv[argv.index("--deadline") + 1])

    assert deadline(plain) == job.JOB_DEADLINE_MINUTES
    assert deadline(agent_turns) == job.JOB_DEADLINE_MINUTES - walks.WALK_MIN + 65
    assert deadline(too_long) == job.MOST_HELD_MINUTES


# Spec: walks.py: `connectors` lists the seed's people and `minutes` is a whole number within the
# longest walk; a walk that breaks either is refused before any job is submitted.
def test_a_real_agent_walk_names_its_people_and_its_minutes() -> None:
    def problems(**fields: object) -> list[str]:
        walk = {"seed": "rg-texts", "segments": SEGMENTS, **fields}
        found: list[str] = walks.shape_problems(walk)
        return found

    assert problems(connectors=["administrator"], minutes=40) == []
    assert problems(connectors="administrator") != []
    assert problems(connectors=[""]) != []
    assert problems(minutes=0) != []
    assert problems(minutes=walks.MOST_WALK_MINUTES + 1) != []
