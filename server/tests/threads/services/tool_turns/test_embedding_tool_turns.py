"""Embedding tool turns (vector-search.md V-4, processes.md P-6): a local model's identity
is in the run, its digest and the recorded runtime; a run reported with another model fails;
a connector that can't fetch the model is told it is older than the tool needs; embeddings
over an API are refused until GTA. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.threads.domain.entries import ProblemPayload
from dmw.threads.domain.tool_turn_entries import (
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import StepOutputPayload
from dmw.threads.protocol.tool_turns import (
    TOOL_MODEL_PROVISIONING_FEATURE,
    ToolModelIdentity,
    tool_run_digest,
)
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.process_support import (
    TOOL_RUNS,
    Proposal,
    embedding_tool,
    tool_step,
    use,
    workflow,
)
from tests.threads.services.tool_turns.test_tool_turns import _entries, _start
from tests.threads.tool_run_support import finish_run, request_of, run_of, runtime_of

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


FICTIONAL_MODEL: Final = ToolModelIdentity.model_validate(
    {
        "location": "local",
        "id": "example-org/fictional-embedder",
        "revision": "0123456789abcdef0123456789abcdef01234567",
        "dimension": 8,
    }
)


async def _embedding_thread(world: World, location: str) -> LoadedThread:
    proposal = Proposal(world)
    tool = await proposal.add(embedding_tool(location))
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("embed", step)]))
    return await _start(world, pipeline, await proposal.merge())


async def test_an_embedding_tool_with_a_local_model_runs_and_its_model_is_recorded(
    world: World,
) -> None:
    """vector-search.md V-4: no route, no key, no provider; the model identity is in the
    run, its digest (the memo key) and the recorded runtime."""
    loaded = await _embedding_thread(world, "local")

    async with connected(world, features=[TOOL_RUNS, TOOL_MODEL_PROVISIONING_FEATURE]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        run = run_of(start)
        request = request_of(start)
        assert run.model_use.value == "embedding"
        assert run.model == FICTIONAL_MODEL
        assert at(request, "model") == FICTIONAL_MODEL.model_dump(mode="json"), "what the SDK reads"
        assert at(start, "route") == {"kind": "tool_runtime", "runtime": "node"}
        inputs = request["inputs"]
        assert isinstance(inputs, dict)
        input_digests: dict[str, str] = {}
        for name, entry in inputs.items():
            assert isinstance(entry, dict)
            input_digests[name] = jcs_digest(entry["value"])
        parameters = request["parameters"]
        assert isinstance(parameters, dict)
        assert run.run_digest == tool_run_digest(
            run.tool.ref, "node", parameters, input_digests, model=FICTIONAL_MODEL
        )
        assert run.run_digest != tool_run_digest(
            run.tool.ref, "node", parameters, input_digests, model=None
        ), "another model (or none) never shares the memo entry"
        await finish_run(socket, start, {"expanded": []})
        await asyncio.sleep(0.2)

    entries = await _entries(world, loaded)
    requested = next(e.payload for e in entries if isinstance(e.payload, ToolTurnRequestedPayload))
    assert requested.run.model == FICTIONAL_MODEL
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome.value == "completed"
    assert finished.provider_contact.value == "none"
    assert finished.runtime is not None
    assert finished.runtime.model == FICTIONAL_MODEL


async def test_a_connector_that_cant_fetch_the_model_is_told_older_and_nothing_runs(
    world: World,
) -> None:
    """TR2-A-01: a connector before `tool_model_provisioning/1` can't fetch a tool's local
    model, so the step says the connector is older than the tool needs, by its reason and on
    the PC its connector names (PK2-T1); a fetch that failed is `tool_model_unavailable`, from
    the connector."""
    loaded = await _embedding_thread(world, "local")

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await asyncio.sleep(0.5)
        assert socket.of_type("turn.start") == []

    entries = await _entries(world, loaded)
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.problem is not None
    assert finished.problem.code == "tool_runtime_unavailable"
    assert finished.problem.details == {
        "reason": "connector_outdated",
        "feature": TOOL_MODEL_PROVISIONING_FEATURE,
        "connector_id": str(world.connector_id),
    }
    assert "older than the tool needs" in finished.problem.detail


async def test_a_run_reported_with_another_model_fails(world: World) -> None:
    loaded = await _embedding_thread(world, "local")

    async with connected(world, features=[TOOL_RUNS, TOOL_MODEL_PROVISIONING_FEATURE]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        other = FICTIONAL_MODEL.model_copy(update={"revision": "f" * 40})
        await finish_run(
            socket,
            start,
            {"expanded": []},
            runtime={**runtime_of(start), "model": other.model_dump(mode="json")},
        )
        await asyncio.sleep(0.2)

    entries = await _entries(world, loaded)
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome.value == "failed"
    assert finished.problem is not None
    assert finished.problem.code == "tool_failed"
    assert not any(isinstance(e.payload, StepOutputPayload) for e in entries)


async def test_an_embedding_tool_over_an_api_is_refused_and_nothing_runs(world: World) -> None:
    """Embeddings over an API wait for GTA (ADR-0020)."""
    loaded = await _embedding_thread(world, "api")

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await asyncio.sleep(0.5)
        assert socket.of_type("turn.start") == []

    problems = [
        e.payload for e in await _entries(world, loaded) if isinstance(e.payload, ProblemPayload)
    ]
    assert [problem.problem.code for problem in problems] == ["tool_runtime_unavailable"]
    assert problems[0].concerns.step_key == "embed"
