"""Spec: G4 (the Workflows lead, 2 Nov; proposal section 0.4 places `plan` and `assess` beside the
main line, on request; decision 5A: every step starts on its own once its inputs are complete).
An on-request step that no later step requires doesn't hold the Run: the runner passes it over
as skipped, the later steps start as 5A says, and it stays to be run by hand; its output, once
it exists, feeds the steps that read it. An on-request step a later step requires still holds
the Run. Through the real path over a disposable MongoDB with a fake connector; fictional
content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import PromptContent, StepContent
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.protocol.turns import InputPurpose
from tests.support import at
from tests.threads.batch_support import finish, started_turns
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ThreadId
    from dmw.threads import LoadedThread, ThreadSettings
    from dmw.threads.domain.entries import ThreadEntry
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

PLAN_TEXT: Final = "Done with the fictional entry."
"""What the fake agent answers, as the plan's output."""


async def test_propose_starts_without_the_plan_nobody_requires(world: World) -> None:
    loaded = await _start(world, plan_required=False)
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        (start,) = started_turns(socket)
    path = (await world.threads.runner.load(thread_id)).path
    assert [request.step_key for request in _requests(path)] == ["propose"]
    assert start["step_key"] == "propose"
    assert _skipped(path) == ["plan"]


async def test_a_plan_a_later_step_requires_still_holds_the_run(world: World) -> None:
    loaded = await _start(world, plan_required=True)
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.runner.advance(thread_id)
        assert socket.of_type("turn.start") == []
    path = (await world.threads.runner.load(thread_id)).path
    assert (_requests(path), _skipped(path)) == ([], [])


async def test_the_review_opens_without_the_assessment_nobody_requires(world: World) -> None:
    proposal = Proposal(world)
    assess = await proposal.add(_agent_step(await _prompt(proposal, "Assess."), inputs={}))
    review = await proposal.add(_review_step())
    pipeline = await proposal.add(
        workflow([use("assess", assess, start="on_request"), use("review", review)])
    )
    loaded = await _started(world, proposal, pipeline, world.settings())
    await world.threads.runner.advance(loaded.thread.thread_id)
    path = (await world.threads.runner.load(loaded.thread.thread_id)).path
    assert _skipped(path) == ["assess"]
    assert [
        entry.payload.step_key
        for entry in path
        if isinstance(entry.payload, HumanStepRequestedPayload)
    ] == ["review"]


async def test_a_plan_run_by_hand_reaches_the_propose_step_that_reads_it(world: World) -> None:
    stops = world.settings().model_copy(update={"stop_before_agent_steps": True})
    loaded = await _start(world, plan_required=False, settings=stops)
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.runner.advance(thread_id)
        assert _skipped((await world.threads.runner.load(thread_id)).path) == ["plan"]
        await _run(world, thread_id, "plan")
        await socket.wait_for("turn.start")
        await finish(socket, str(started_turns(socket)[0]["turn_id"]))
        await _run(world, thread_id, "propose")
        await socket.wait_for("turn.start", count=2)
        proposing = started_turns(socket)[1]
    assert proposing["step_key"] == "propose"
    prompt = [
        str(at(block, "text"))
        for block in _blocks(proposing)
        if at(block, "purpose") == InputPurpose.STEP_PROMPT.value
    ]
    assert prompt == [f"Propose, with this plan: {PLAN_TEXT}"]


async def _start(
    world: World, *, plan_required: bool, settings: ThreadSettings | None = None
) -> LoadedThread:
    """plan (on request) → propose, which reads the plan's answer as an input `plan`."""
    proposal = Proposal(world)
    plan = await proposal.add(_agent_step(await _prompt(proposal, "Plan."), inputs={}))
    propose = await proposal.add(
        _agent_step(
            await _prompt(proposal, "Propose, with this plan: {plan}"),
            inputs={"plan": {"accepts": ["text"], "required": plan_required}},
        )
    )
    pipeline = await proposal.add(
        workflow(
            [
                use("plan", plan, start="on_request"),
                use("propose", propose, {"plan": {"from_step": "plan", "part": "answer"}}),
            ]
        )
    )
    return await _started(world, proposal, pipeline, settings or world.settings())


async def _started(
    world: World, proposal: Proposal, pipeline: str, settings: ThreadSettings
) -> LoadedThread:
    version = await proposal.merge()
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Plan and propose for a fictional entry",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=settings,
        actor=world.host,
        client_key="start",
    )


async def _prompt(proposal: Proposal, text: str) -> str:
    return await proposal.add(PromptContent(kind="prompt", name=text, text=text))


def _agent_step(prompt: str, *, inputs: dict[str, object]) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "agent",
                "name": "A fictional agent step",
                "description": "Answers in a sentence.",
                "prompt": prompt,
                "placeholders": {name: {"source": "input", "input": name} for name in inputs},
                "inputs": inputs,
                "skills": [],
                "tools": {"dmw": [], "item_tools": [], "skill_servers": []},
                "output": {"kind": "text"},
                "session": {"mode": "isolated"},
                "context_compaction": {"method": "none", "version": 1, "parameters": {}},
                "requirements": [{"capability": "text", "equals": True}],
                "limits": None,
            },
        }
    )


def _review_step() -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Review the fictional entry",
                "description": "A participant says what they think.",
                "instructions": "Say what you think.",
                "inputs": {},
                "response": {"kind": "text"},
            },
        }
    )


async def _run(world: World, thread_id: ThreadId, step_key: str) -> None:
    await world.threads.conversation.request_turn(
        thread_id,
        turn_kind=TurnKind.STEP,
        step_key=step_key,
        step=None,
        input_entries={},
        input_values={},
        client_key=f"run-{step_key}",
        actor=world.host,
    )


def _requests(path: Sequence[ThreadEntry]) -> list[TurnRequestedPayload]:
    return [entry.payload for entry in path if isinstance(entry.payload, TurnRequestedPayload)]


def _skipped(path: Sequence[ThreadEntry]) -> list[str | None]:
    return [
        entry.payload.step_key
        for entry in path
        if isinstance(entry.payload, WorkflowEventPayload)
        and entry.payload.event is WorkflowEventKind.SKIPPED
    ]


def _blocks(start: dict[str, object]) -> list[object]:
    blocks = start["input"]
    assert isinstance(blocks, list)
    return blocks
