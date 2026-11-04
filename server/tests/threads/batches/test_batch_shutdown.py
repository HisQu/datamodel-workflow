"""Shutting module C down lets the work a batch round left in the background finish
before the database closes (`ThreadsModule.shut_down`, called by the lifespan)."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.background_tasks import BackgroundTasks
from dmw.threads.batches import HumanStepHandling
from tests.threads.batch_support import (
    annotate_and_finish,
    content_annotation_workflow,
    planned_batch,
    started_turns,
    with_entries,
)
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.workflow_event_entries import StepAction
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


class _HeldSkips:
    """The batch's hosting port, holding each step skip until the test lets it go."""

    def __init__(self, hosting: Hosting) -> None:
        self._hosting = hosting
        self.reached = asyncio.Event()
        self.release = asyncio.Event()
        self.skipped: list[str | None] = []

    async def workflow_action(
        self,
        thread_id: ThreadId,
        *,
        event: StepAction,
        step_key: str | None,
        expected_last_entry: int,
        actor: UserId,
    ) -> ThreadEntry:
        self.reached.set()
        await self.release.wait()
        entry = await self._hosting.workflow_action(
            thread_id,
            event=event,
            step_key=step_key,
            expected_last_entry=expected_last_entry,
            actor=actor,
        )
        self.skipped.append(step_key)
        return entry

    def __getattr__(self, name: str) -> object:
        return getattr(self._hosting, name)


async def test_shutting_down_waits_for_the_step_skip_a_batch_round_deferred(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A round skips a waiting human step only once the child's append has returned, so
    the skip runs in the background. Cut off by shutdown, it would meet a closed
    database and leave the batch running."""
    items = world.threads.batches.scheduler._items  # noqa: SLF001 - the round's hosting port
    held = _HeldSkips(items._hosting)  # noqa: SLF001
    items._hosting = held  # type: ignore[assignment]  # noqa: SLF001
    corpus = await with_entries(world, 1)
    reviewed = await content_annotation_workflow(world, review=True)
    async with connected(world) as socket:
        batch = await planned_batch(
            world,
            corpus,
            scope={"documents": ["2/1"]},
            workflow_version=reviewed,
            human_steps=HumanStepHandling.SKIP,
        )
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start")
        (start,) = started_turns(socket)
        await annotate_and_finish(world, socket, start)
        await asyncio.wait_for(held.reached.wait(), 5)

        waits = BackgroundTasks.wait
        batch_work = world.threads.batches.background

        async def releasing_the_skip(
            tasks: BackgroundTasks, timeout_seconds: float | None = None
        ) -> None:
            if tasks is batch_work:
                held.release.set()  # the skip goes on once shutdown waits for the batch's work
            await waits(tasks, timeout_seconds)

        monkeypatch.setattr(BackgroundTasks, "wait", releasing_the_skip)
        await world.threads.shut_down()
        monkeypatch.undo()
        assert held.skipped == ["review"], "shutdown returned before the deferred skip ended"
        # The skip wakes the runner (F162): shutdown returns only once nothing woken is left.
        assert world.threads.wakes.idle, "shutdown returned with a woken advance left running"
