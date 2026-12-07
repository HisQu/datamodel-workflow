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
