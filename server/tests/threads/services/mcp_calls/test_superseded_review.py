"""Spec: threads.md, As built: fork continuation and reruns, RF-03 (Sol review, 26 Oct). The
agent step runs again while its review waits: a `superseded` event withdraws the waiting
request before the rerun, an answer to that request stays in the history and settles
nothing, and once the rerun finishes the review is asked again against the new output,
whose answer alone is proposed. Through the real path over a disposable MongoDB with a fake
connector; fictional entries only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.threads.domain.entries import (
    HumanInputPayload,
    HumanStepRequestedPayload,
    WorkflowEventKind,
    WorkflowEventPayload,
)
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import AnnotationSet, TurnRequestedPayload
from dmw.threads.protocol.turns import TurnKind
from tests.threads.batch_support import (
    annotate_and_finish,
    content_annotation_workflow,
    settle,
    started_turns,
)
from tests.threads.hub_support import connected
from tests.threads.services.mcp_calls.test_reviewed_annotation_proposals import (
    _artifact,
    _proposals,
)

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.entries import ThreadEntry
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _shown(world: World, thread_id: ThreadId, request_entry: int) -> AnnotationSet:
    path = (await world.threads.runner.load(thread_id)).path
    request = next(entry.payload for entry in path if entry.number == request_entry)
    assert isinstance(request, HumanStepRequestedPayload)
    reviewed = request.reviewed_input()
    assert reviewed is not None
    assert isinstance(reviewed.value, AnnotationSet)
    return reviewed.value


async def _confirm(world: World, thread_id: ThreadId, request_entry: int, key: str) -> ThreadEntry:
    return await world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=request_entry,
        comment=None,
        choice=None,
        result=await _shown(world, thread_id, request_entry),
        client_key=key,
        actor=world.host,
    )


async def test_a_rerun_supersedes_the_waiting_review_and_asks_again(world: World) -> None:
    pipeline, version = await content_annotation_workflow(world, review_output=True)
    async with connected(world) as socket:
        loaded = await world.threads.starts.start(
            project_id=world.project_id,
            title="Annotate a fictional entry",
            workflow=pipeline,
            bindings=world.bindings.model_copy(update={"content_version": str(version)}),
            settings=world.settings(),
            actor=world.host,
            client_key="start",
        )
        thread_id = loaded.thread.thread_id
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        await annotate_and_finish(world, socket, started_turns(socket)[0], place="Nirgendwo")
        await settle()
        waiting = (await world.threads.runner.load(thread_id)).view.open_human_step
        assert waiting is not None

        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="annotate",
            step=None,
            input_entries={},
            client_key="rerun",
            actor=world.host,
        )
        rerunning = await world.threads.runner.load(thread_id)
        superseded = next(
            entry
            for entry in rerunning.path
            if isinstance(entry.payload, WorkflowEventPayload)
            and entry.payload.event is WorkflowEventKind.SUPERSEDED
        )
        assert isinstance(superseded.payload, WorkflowEventPayload)
        assert superseded.payload.request_entry == waiting.request_entry
        assert isinstance(rerunning.path[superseded.number].payload, TurnRequestedPayload), (
            "the supersession is written right before the rerun"
        )
        assert rerunning.view.open_human_step is None
        assert rerunning.view.step_progress["review"].state is StepProgressState.NOT_DUE

        # An answer to the older output while the agent runs: kept, and it settles nothing.
        late = await _confirm(world, thread_id, waiting.request_entry, "late")
        assert isinstance(late.payload, HumanInputPayload)
        after_late = await world.threads.runner.load(thread_id)
        assert after_late.view.step_progress["review"].state is StepProgressState.NOT_DUE

        await socket.wait_for("turn.start", count=2)
        await annotate_and_finish(world, socket, started_turns(socket)[1], place="Fabelmann")
        await settle()
        asked = (await world.threads.runner.load(thread_id)).view.open_human_step
        assert asked is not None
        assert asked.request_entry > superseded.number, "asked again, for the new output"
        shown = await _shown(world, thread_id, asked.request_entry)
        assert [mark.quote for mark in shown.annotations] == ["Fabelmann"]

        answer = await _confirm(world, thread_id, asked.request_entry, "new")
        await settle()

    done = await world.threads.runner.load(thread_id)
    assert done.view.step_progress["review"].state is StepProgressState.DONE
    (proposal,) = await _proposals(world)
    assert proposal.origin is not None
    assert [ref.entry_number for ref in proposal.origin.thread_entries] == [answer.number]
    content = await _artifact(world, proposal)
    assert isinstance(content, dict)
    assert [mark["quote"] for mark in content["annotations"]] == ["Fabelmann"]
