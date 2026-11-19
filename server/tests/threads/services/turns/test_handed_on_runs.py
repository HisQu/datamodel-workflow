"""Spec: #100 cut 1b (the orchestrator, 19 Nov 18:23; ADR-0047 D3): a person who passes a
review over by hand in a single Run hands on what it reviewed. The agent step that reads the
review's result then does not start by itself, so no work starts on a value nobody reviewed;
a person's Run starts it, with the agent's marks handed on. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.refs import VersionRef
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind
from dmw.threads.protocol.turns import TurnKind
from tests.content.fictional_definitions import PROPOSAL_PROMPT, proposal_step
from tests.threads.batch_support import (
    REVIEW_OUTPUT_STEP,
    annotate_and_finish,
    settle,
    started_turns,
    turn_requests,
)
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.kernel.refs import CollectionVersionRef
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

PLACE = "Nirgendwo"
"""A place the fictional entry's head names, so the agent's mark anchors."""


async def _annotate_review_refine(world: World) -> tuple[VersionRef, CollectionVersionRef]:
    """An agent step marks the entry, a review confirms the marks, and a second agent step
    reads the review's result; the Workflow and its content version."""
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = await proposal.add(LABELS)
    annotate = await proposal.add(
        annotation_step(
            prompt, labels.split("@")[0], required=True, destination="content_change_set"
        )
    )
    review = await proposal.add(REVIEW_OUTPUT_STEP)
    refine = await proposal.add(proposal_step(await proposal.add(PROPOSAL_PROMPT)))
    pipeline = await proposal.add(
        workflow(
            [
                use("annotate", annotate),
                use("review", review, {"annotations": {"from_step": "annotate", "part": "result"}}),
                use("refine", refine, {"annotations": {"from_step": "review", "part": "result"}}),
            ]
        )
    )
    return VersionRef.parse(pipeline), await proposal.merge()


async def test_a_person_runs_the_step_a_passed_over_review_hands_on_to(world: World) -> None:
    pipeline, version = await _annotate_review_refine(world)
    started = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional run",
        workflow=pipeline,
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="handed-on",
    )
    thread_id = started.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        await annotate_and_finish(world, socket, started_turns(socket)[0], place=PLACE)
        await settle(world, socket)
        view = (await world.threads.runner.load(thread_id)).view
        assert view.open_human_step is not None, "the review waits"
        await world.threads.hosting.workflow_action(
            thread_id,
            event=WorkflowEventKind.SKIPPED,
            step_key="review",
            expected_last_entry=view.last_number,
            actor=world.host,
        )
        await settle(world, socket)
        assert len(started_turns(socket)) == 1, "the step the hand-on fills does not start"

        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="refine",
            step=None,
            input_entries={},
            client_key="run-refine",
            actor=world.host,
        )
        await socket.wait_for("turn.start", count=2)

    path = list((await world.threads.runner.load(thread_id)).path)
    refined = turn_requests(path)[-1]
    assert refined.step_key == "refine"
    assert PLACE in "".join(block.text for block in refined.input), "the agent's marks"
