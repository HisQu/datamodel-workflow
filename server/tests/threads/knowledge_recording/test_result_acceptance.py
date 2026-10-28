"""Spec: a knowledge-data result is accepted or rejected only in its acceptance step,
"Accept the knowledge data" (ADR-0026 slice 3a, D2, D3, Q8). A result no Workflow's own step
decides gets a run started for it by a curator, and opening its review again finds that
run. Only a curator of the result answers, once; a step in another Thread is read-only.
MongoDB; fictional facts and people only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import StepContent, WorkflowInputDeclaration, WorkflowPurpose
from dmw.data import AcceptanceSubject, CurationDecisionKind, ResultKey
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, UserId
from tests.data.knowledge import fictional_facts as fictional
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.threads.knowledge_recording.acceptance_threads import AcceptanceStep
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

CURATOR: Final = UserId.generate()
_RESULT_INPUT: Final = WorkflowInputDeclaration.model_validate(
    {
        "name": "result",
        "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
        "required": True,
        "label": "Result",
        "description": "The result to decide.",
        "destination": "accept.result",
    }
)


async def _accept_workflow(world: World) -> None:
    """A fictional "Accept the knowledge data": one acceptance step, run with the key."""
    proposal = Proposal(world)
    step = await proposal.add(
        StepContent.model_validate(
            {
                "kind": "step",
                "definition": {
                    "kind": "human",
                    "name": "Accept the knowledge data",
                    "description": "Curators decide the result.",
                    "instructions": "Accept or reject it.",
                    "inputs": {"result": {"accepts": ["text"], "required": True}},
                    "response": {"kind": "decide_results", "input": "result"},
                },
            }
        )
    )
    shipped = workflow([use("accept", step)]).model_copy(
        update={"purpose": WorkflowPurpose.ACCEPT_RESULTS, "declared_inputs": (_RESULT_INPUT,)}
    )
    await proposal.add(shipped)
    await proposal.merge()


def _result(world: World) -> ResultKey:
    """A fictional result of the World's project that no Workflow's step decides."""
    facts = fictional.agent_facts(output_entry=7).model_copy(
        update={"project_id": str(world.project_id)}
    )
    world.knowledge.recorded.append(facts)
    return facts.key


async def _waiting_request(world: World, step: AcceptanceStep) -> int:
    loaded = await world.threads.runner.load(step.thread_id)
    waiting = loaded.view.open_human_step
    assert waiting is not None, "the acceptance step waits for a curator"
    assert waiting.step_key == step.step_key
    return waiting.request_entry


async def _answer(
    world: World,
    step: AcceptanceStep,
    request: int,
    *,
    choice: str,
    actor: UserId,
    key: str,
    comment: str | None = None,
) -> None:
    await world.threads.conversation.record_human_input(
        step.thread_id,
        answers_entry=request,
        comment=comment,
        choice=choice,
        result=None,
        client_key=key,
        actor=actor,
    )


async def test_a_result_no_workflow_decides_is_accepted_in_the_run_a_curator_opens(
    world: World,
) -> None:
    await _accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source = _result(world)
    acceptances = world.threads.knowledge.acceptance_threads

    step = await acceptances.ensure(source, CURATOR)
    request = await _waiting_request(world, step)
    assert await acceptances.ensure(source, CURATOR) == step, "opening it again finds the run"
    assert world.knowledge.subjects[str(source)].is_step(str(step.thread_id), step.step_key)

    with pytest.raises(DmwError) as refused:
        await _answer(world, step, request, choice="accept", actor=world.host, key="by-host")
    assert refused.value.code is ErrorCode.PERMISSION_DENIED, "the host is no curator"

    await _answer(world, step, request, choice="accept", actor=CURATOR, key="accept")
    await _answer(world, step, request, choice="accept", actor=CURATOR, key="accept")

    kind, curator, _ = world.knowledge.decided[str(source)]
    assert (kind, curator) == (CurationDecisionKind.ACCEPT, str(CURATOR)), "decided once"
    loaded = await world.threads.runner.load(step.thread_id)
    assert loaded.view.open_human_step is None, "the answer settles the step"


async def test_an_acceptance_step_in_another_thread_is_read_only(world: World) -> None:
    await _accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source = _result(world)
    step = await world.threads.knowledge.acceptance_threads.ensure(source, CURATOR)
    request = await _waiting_request(world, step)
    # Another Thread's step claimed the result first, as a fork's would find it claimed.
    world.knowledge.subjects[str(source)] = AcceptanceSubject(
        thread_id=str(ThreadId.generate()), step_key="accept", claimed_at=datetime.now(UTC)
    )

    with pytest.raises(DmwError) as refused:
        await _answer(world, step, request, choice="accept", actor=CURATOR, key="elsewhere")

    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert str(source) not in world.knowledge.decided


async def test_an_answer_that_is_neither_accept_nor_reject_decides_nothing(world: World) -> None:
    await _accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source = _result(world)
    step = await world.threads.knowledge.acceptance_threads.ensure(source, CURATOR)
    request = await _waiting_request(world, step)

    with pytest.raises(DmwError) as refused:
        await _answer(world, step, request, choice="withdraw", actor=CURATOR, key="withdraw")

    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    assert str(source) not in world.knowledge.decided
