"""Retire and withdraw (process-governance.md PG-6, Q-99 decided (c) by Johannes,
2026-10-20): retiring is housekeeping, so running Threads and batches already started finish
on their pinned versions while new ones are refused; withdrawing stops a bad apple in
running work too, before the next turn, and a batch pauses for it without counting a run of
failures. Fictional data only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.routes.content.project_content.process_listing_bodies import (
    WorkflowListingEntryBody,
)
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.content.public.process import StepContent
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import AgentSessionKey, ThreadId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.batches import BatchItemState, BatchState, PauseReason
from dmw.threads.domain.entries import ProblemPayload
from dmw.threads.services.output_checks.annotations import AnnotationDraft
from tests.support import at
from tests.threads.batch_support import (
    REVIEW_STEP,
    annotate_and_finish,
    finish,
    planned_batch,
    settle,
    started_turns,
    with_entries,
)
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from dmw.content.public.project import ItemContent
    from dmw.threads import LoadedThread
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]
ENTRIES: Final = 3

DEPRECATED = ItemLifecycle(state=LifecycleState.DEPRECATED, reason="Fictional.", replaced_by="none")
RETIRED = ItemLifecycle(state=LifecycleState.RETIRED, reason="Fictional: merged into another.")
WITHDRAWN = ItemLifecycle(state=LifecycleState.WITHDRAWN, reason="Fictional: it marks wrongly.")


@dataclass(frozen=True, slots=True)
class _Pipeline:
    """A merged Workflow: annotate (an agent step with a prompt), then a human review."""

    workflow: VersionRef
    version: CollectionVersionRef
    prompt: str
    review: str
    content: ItemContent


async def _pipeline(world: World) -> _Pipeline:
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = await proposal.add(LABELS)
    step = await proposal.add(
        annotation_step(
            prompt, labels.split("@")[0], required=True, destination="content_change_set"
        )
    )
    review = await proposal.add(REVIEW_STEP)
    content = workflow([use("annotate", step), use("review", review)])
    pipeline = await proposal.add(content)
    version = await proposal.merge()
    return _Pipeline(VersionRef.parse(pipeline), version, prompt, review, content)


def _with_lifecycle(content: ItemContent, lifecycle: ItemLifecycle) -> ItemContent:
    if isinstance(content, StepContent):
        definition = content.definition.model_copy(update={"lifecycle": lifecycle})
        return content.model_copy(update={"definition": definition})
    return content.model_copy(update={"lifecycle": lifecycle})


async def _set_lifecycle(
    world: World, reference: str, content: ItemContent, *lifecycles: ItemLifecycle
) -> CollectionVersionRef:
    """One reviewed change set, one commit per transition; the version it merges."""
    change = Proposal(world)
    item_id = VersionRef.parse(reference).item_id
    for lifecycle in lifecycles:
        await change.replace(item_id, _with_lifecycle(content, lifecycle))
    return await change.merge()


async def _start(world: World, pipeline: _Pipeline, key: str = "start") -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Mark a fictional entry",
        workflow=pipeline.workflow,
        bindings=world.bindings.model_copy(update={"content_version": str(pipeline.version)}),
        settings=world.settings(),
        actor=world.host,
        client_key=key,
    )


async def _mark_and_finish(
    world: World, socket: FakeConnectorSocket, start: dict[str, object]
) -> None:
    """Submit one mark on the default entry's head, then finish the turn."""
    turn_id = str(start["turn_id"])
    socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})

    active = await wait_until(
        lambda: world.threads.tool_support.active_turn(
            ThreadId.parse(str(start["thread_id"])),
            AgentSessionKey.parse(str(at(start, "agent_session", "key"))),
        ),
        f"turn {turn_id} to accept tool calls",
        within=5,
    )
    await world.threads.tool_support.submit_annotations(
        active, [AnnotationDraft("head", "Nirgendwo", 1, "place", "")], document=None
    )
    await finish(socket, turn_id)


async def _problems(world: World, loaded: LoadedThread) -> list[ProblemPayload]:
    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    return [entry.payload for entry in entries if isinstance(entry.payload, ProblemPayload)]


async def test_the_workflow_listing_says_a_retired_workflow_starts_no_new_work(
    world: World,
) -> None:
    """#251: the lists mark a retired Workflow and link its replacement, and the start
    choosers leave it out, by what module B's listing serves."""
    pipeline = await _pipeline(world)
    replaced = RETIRED.model_copy(update={"replaced_by": "none"})
    version = await _set_lifecycle(
        world, str(pipeline.workflow), pipeline.content, DEPRECATED, replaced
    )
    listing = await world.content.process_lifecycles.current_workflows(
        await world.content.process_contracts.list_workflows(version, text_filter=None)
    )
    (entry,) = [e for e in listing.workflows if e.reference.item_id == pipeline.workflow.item_id]
    served = WorkflowListingEntryBody.of(entry, None, None)
    assert served.lifecycle.state is LifecycleState.RETIRED
    assert served.lifecycle.replaced_by == "none"
    assert served.starts_new_work is False


async def test_a_running_thread_finishes_after_a_retirement(world: World) -> None:
    pipeline = await _pipeline(world)
    loaded = await _start(world, pipeline)
    await _set_lifecycle(world, pipeline.prompt, ANNOTATION_PROMPT, DEPRECATED, RETIRED)

    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start", count=1)
        await _mark_and_finish(world, socket, started_turns(socket)[0])
        await settle(world, socket)

    reloaded = await world.threads.runner.load(loaded.thread.thread_id)
    assert await _problems(world, loaded) == []
    assert reloaded.view.open_human_step is not None, "the next step runs on its pinned version"


async def test_a_running_thread_stops_before_its_next_turn_on_a_withdrawal(world: World) -> None:
    pipeline = await _pipeline(world)
    loaded = await _start(world, pipeline)
    await _set_lifecycle(world, pipeline.prompt, ANNOTATION_PROMPT, WITHDRAWN)

    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await settle(world, socket)
        assert socket.of_type("turn.start") == []

    (problem,) = await _problems(world, loaded)
    assert problem.problem.code == "item_withdrawn"
    assert "it marks wrongly" in problem.problem.detail
    assert problem.concerns.step_key == "annotate"


@pytest.mark.parametrize(
    ("lifecycles", "code"),
    [((DEPRECATED, RETIRED), ErrorCode.ITEM_RETIRED), ((WITHDRAWN,), ErrorCode.ITEM_WITHDRAWN)],
    ids=["retired", "withdrawn"],
)
async def test_new_threads_and_new_batches_are_refused(
    world: World, lifecycles: tuple[ItemLifecycle, ...], code: ErrorCode
) -> None:
    pipeline = await _pipeline(world)
    corpus = await with_entries(world, 1)
    workflow_version = (pipeline.workflow, pipeline.version)
    async with connected(world):
        planned = await planned_batch(
            world, corpus, workflow_version=workflow_version, client_key="early"
        )
        await _set_lifecycle(world, pipeline.review, REVIEW_STEP, *lifecycles)

        with pytest.raises(DmwError) as thread_start:
            await _start(world, pipeline, key="late")
        with pytest.raises(DmwError) as batch_plan:
            await planned_batch(world, corpus, workflow_version=workflow_version, client_key="late")
        with pytest.raises(DmwError) as batch_start:
            await world.threads.batches.controls.start(planned.batch_id, world.host)

    assert {thread_start.value.code, batch_plan.value.code, batch_start.value.code} == {code}


async def test_a_started_batch_completes_after_a_retirement(world: World) -> None:
    pipeline = await _pipeline(world)
    corpus = await with_entries(world, 1)
    async with connected(world) as socket:
        batch = await planned_batch(
            world,
            corpus,
            concurrency=1,
            scope={"documents": ["2/1"]},
            workflow_version=(pipeline.workflow, pipeline.version),
        )
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=1)
        await _set_lifecycle(world, pipeline.prompt, ANNOTATION_PROMPT, DEPRECATED, RETIRED)
        await annotate_and_finish(world, socket, started_turns(socket)[0])
        await settle(world, socket)

    (item,) = await world.threads.batches.storage.items.all_of(batch.batch_id)
    assert item.state is BatchItemState.WAITING_FOR_HUMAN, "the review runs on its pin"
    assert item.problem is None


async def test_a_retirement_lets_a_started_batch_start_its_remaining_items(world: World) -> None:
    pipeline = await _pipeline(world)
    corpus = await with_entries(world, ENTRIES)
    async with connected(world) as socket:
        batch = await planned_batch(
            world,
            corpus,
            concurrency=1,
            scope={"documents": [f"2/{number}" for number in range(1, ENTRIES + 1)]},
            workflow_version=(pipeline.workflow, pipeline.version),
        )
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=1)
        await _set_lifecycle(world, pipeline.review, REVIEW_STEP, DEPRECATED, RETIRED)
        for count in range(1, ENTRIES + 1):
            await socket.wait_for("turn.start", count=count)
            await annotate_and_finish(world, socket, started_turns(socket)[count - 1])
        await settle(world, socket)

    items = await world.threads.batches.storage.items.all_of(batch.batch_id)
    assert [item.state for item in items] == [BatchItemState.WAITING_FOR_HUMAN] * ENTRIES
    assert (await world.threads.batches.reads.batch(batch.batch_id)).state is BatchState.RUNNING


async def test_a_withdrawal_stops_a_batch_item_and_pauses_without_counting_failures(
    world: World,
) -> None:
    pipeline = await _pipeline(world)
    corpus = await with_entries(world, ENTRIES)
    async with connected(world) as socket:
        batch = await planned_batch(
            world,
            corpus,
            concurrency=1,
            scope={"documents": [f"2/{number}" for number in range(1, ENTRIES + 1)]},
            workflow_version=(pipeline.workflow, pipeline.version),
        )
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=1)
        await _set_lifecycle(world, pipeline.review, REVIEW_STEP, WITHDRAWN)
        await annotate_and_finish(world, socket, started_turns(socket)[0])
        await settle(world, socket)
        assert len(started_turns(socket)) == 1, "no further item starts"

    view = await world.threads.batches.reads.view(batch.batch_id)
    assert (view.batch.state, view.batch.pause_reason) == (
        BatchState.PAUSED,
        PauseReason.ITEM_WITHDRAWN,
    )
    assert view.batch.consecutive_failures == 0
    items = await world.threads.batches.storage.items.all_of(batch.batch_id)
    stopped = [item for item in items if item.state is BatchItemState.FAILED]
    assert [item.problem.code for item in stopped if item.problem is not None] == ["item_withdrawn"]
    assert view.progress.counts.of(BatchItemState.PENDING) == ENTRIES - 1
