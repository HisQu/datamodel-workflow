"""Fictional set-up of acceptance runs (ADR-0026 slice 3a), for the acceptance tests: a curator,
"Accept the knowledge data", and a recorded result of a run of the World's project."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import (
    BaseType,
    StepContent,
    WorkflowInputDeclaration,
    WorkflowPurpose,
)
from dmw.kernel.ids import UserId
from dmw.kernel.refs import VersionRef
from tests.data.knowledge import fictional_facts as fictional
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.data import ResultKey
    from dmw.threads.knowledge_recording.acceptance_threads import AcceptanceStep
    from tests.threads.support import World

CURATOR: Final = UserId.generate()
_RESULT_INPUT: Final = WorkflowInputDeclaration.model_validate(
    {
        "name": "result",
        "accepts": [{"type": BaseType.RECORDED_RESULT.value}],
        "required": True,
        "label": "Result",
        "description": "The result to decide.",
        "destination": "accept.result",
    }
)


async def accept_workflow(world: World) -> VersionRef:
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
                    "inputs": {"result": {"accepts": ["result"], "required": True}},
                    "response": {"kind": "decide_results", "input": "result"},
                },
            }
        )
    )
    # Its own name, as the library's: one current Workflow holds a name (workflow-names WN-1),
    # so another of this project's under `workflow`'s name would be its next version.
    shipped = workflow([use("accept", step)]).model_copy(
        update={
            "name": "Accept the knowledge data",
            "purpose": WorkflowPurpose.ACCEPT_RESULTS,
            "declared_inputs": (_RESULT_INPUT,),
        }
    )
    reference = VersionRef.parse(await proposal.add(shipped))
    await proposal.merge()
    return reference


async def run_thread(world: World, workflow: VersionRef, version: str | None = None) -> str:
    started = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional run",
        workflow=workflow,
        bindings=world.bindings
        if version is None
        else world.bindings.model_copy(update={"content_version": version}),
        settings=world.settings(),
        actor=world.host,
        client_key=f"run-{str(workflow.version)[:8]}",
    )
    return str(started.thread.thread_id)


async def recorded_result(
    world: World, *, workflow: VersionRef | None = None, version: str | None = None
) -> ResultKey:
    """A fictional agent output of a run of the World's project; the World's own Workflow
    has no review step, so no step of its own decides the output."""
    facts = fictional.agent_facts(output_entry=7)
    generation = facts.generation.model_copy(update={"step_key": "annotate"})
    facts = facts.model_copy(
        update={
            "project_id": str(world.project_id),
            "thread_id": await run_thread(world, workflow or world.workflow, version),
            "generation": generation,
        }
    )
    world.knowledge.recorded.append(facts)
    return facts.key


async def waiting_request(world: World, step: AcceptanceStep) -> int:
    loaded = await world.threads.runner.load(step.thread_id)
    waiting = loaded.view.open_human_step
    assert waiting is not None, "the acceptance step waits for a curator"
    assert waiting.step_key == step.step_key
    return waiting.request_entry


async def answer_step(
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
