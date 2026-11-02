"""Walks with a real agent (scripts/sandbox_runner/walks.py `connectors`, `minutes`, `exports`):
their job runs where the fleet account's Codex is signed in, waits as long as the agent's turns
take, and saves the Runs it recorded through API fields the server publishes."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

sandbox_runner: ModuleType = importlib.import_module("sandbox_runner")
job: ModuleType = importlib.import_module("sandbox_runner.job")
walks: ModuleType = importlib.import_module("sandbox_runner.walks")

SCHEMA: Final = Path(__file__).resolve().parents[3] / "schema" / "openapi.json"
SOURCES: Final = job.Sources(Path(), "a" * 40, "a" * 40, None)
SEGMENTS: Final = [{"as": "administrator", "actions": [{"goto": "/threads"}]}]


def walk(**fields: object) -> object:
    return walks.Walk(name="w", seed="rg-texts", text="{}", **fields)


# Spec: the orchestrator, 2 Nov 2026, after Johannes ("the setup jobs themselves should take care
# of that"): a real-agent job is pinned to the host where the fleet account's Codex sign-in lives,
# says so as its pin's reason, and checks the sign-in there as its first step; without a host
# named it is refused before anything is submitted. Other walks go wherever their kind fits.
def test_a_walk_with_a_real_agent_runs_where_codex_is_signed_in_and_checks_first() -> None:
    with_agent = job.spec([walk(connectors=("administrator",))], SOURCES, None, "signed-in-host")
    without = job.spec([walk()], SOURCES, None, "signed-in-host")

    assert with_agent["requires"]["hosts"] == ["signed-in-host"]
    assert "Codex sign-in" in with_agent["pin_reason"]
    assert with_agent["steps"][0] == job.SIGN_IN_PROBE
    assert len(with_agent["steps"]) == len(without["steps"]) + 1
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


# Spec: walks.py `exports`: a recording needs an agent, and each recording is a seed's saved
# run by its file name; a walk that breaks either is refused before any job is submitted.
def test_a_recording_names_its_agent_and_its_saved_run() -> None:
    export = {"project": "RG", "title": "^Modelling", "file": "03-modelling-rg3-10300058.json"}

    def problems(**fields: object) -> list[str]:
        walk = {"seed": "rg-texts", "segments": SEGMENTS, **fields}
        found: list[str] = walks.shape_problems(walk)
        return found

    assert problems(connectors=["administrator"], exports=[export]) == []
    assert problems(exports=[export]) != []
    assert problems(connectors=["administrator"], exports=[{**export, "file": "run.json"}]) != []
    assert problems(connectors=["administrator"], exports=[{**export, "title": "("}]) != []


# Spec: the sandbox seed's lesson (test_sandbox_accounts_contract.py): a caller outside the
# server breaks silently when a route changes. The export finds its Run and detaches it through
# these routes and reads only these fields of their answers (job_body.export_one, recorded_run).
def test_the_export_reads_only_what_the_api_publishes() -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    paths, models = schema["paths"], schema["components"]["schemas"]

    for path, method in (
        ("/api/projects", "get"),
        ("/api/projects/{project_id}/threads", "get"),
        ("/api/threads/{thread_id}", "get"),
        ("/api/threads/{thread_id}/detach", "post"),
    ):
        assert method in paths[path], f"{method.upper()} {path}"
    assert {"id", "name"} <= set(models["ProjectBody"]["properties"])
    assert {"thread_id", "title", "created_at"} <= set(models["ThreadListing"]["properties"])
    assert "facts" in models["ThreadBody"]["properties"]
    assert "state" in models["ThreadFacts"]["properties"]
