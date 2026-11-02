"""Spec: threads.md, As built: content annotations after review (E-04). A stop after B
reserved a chunk's change set, before its edits were committed, leaves the chunk
proposing. The next round finishes that change set through its client key; it does not
take the unfinished record for a proposal by its origin. Disposable MongoDB, fake
connector, fictional entries only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.threads.batches import ChunkState
from tests.threads.batch_support import (
    annotate_and_finish,
    chunked,
    content_annotation_workflow,
    planned_batch,
    settle,
    started_turns,
    with_entries,
)
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.content.public.versioning import ChangeSetRecord
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _grouped(world: World) -> list[ChangeSetRecord]:
    listed = await world.content.project_change_sets.list_change_sets(
        world.project_id, state=None, limit=50, with_pending_proposals=True
    )
    return [record for record in listed if record.title.startswith("Fictional batch:")]


async def test_a_chunk_cut_off_after_its_reservation_finishes_that_change_set(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus = await with_entries(world, 1)
    annotating = await content_annotation_workflow(world)
    change_sets = type(world.content.project_change_sets)
    resume = change_sets._resume_proposal  # noqa: SLF001 - the step after B's reservation

    async def stopped(*_: object, **__: object) -> None:
        # Not a DmwError: as if the server stopped, so the chunk is not marked failed.
        message = "The fictional server stopped."
        raise RuntimeError(message)

    monkeypatch.setattr(change_sets, "_resume_proposal", stopped)
    async with connected(world) as socket:
        batch = await planned_batch(
            world,
            corpus,
            scope={"documents": ["2/1"]},
            workflow_version=annotating,
            change_sets=chunked(1),
        )
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start")
        for start in started_turns(socket):
            await annotate_and_finish(world, socket, start)
        await settle(world, socket)

    (cut_off,) = await world.threads.batches.storage.chunks.of_batch(batch.batch_id)
    assert cut_off.state is ChunkState.PROPOSING
    (reserved,) = await _grouped(world)
    assert reserved.client_key is not None
    assert not reserved.proposal_ready

    monkeypatch.setattr(change_sets, "_resume_proposal", resume)
    stored = await world.threads.batches.storage.batches.find(batch.batch_id)
    assert stored is not None
    await world.threads.batches.chunks.collect(stored, finishing=True)

    (chunk,) = await world.threads.batches.storage.chunks.of_batch(batch.batch_id)
    assert (chunk.state, chunk.change_set_id) == (ChunkState.PROPOSED, reserved.change_set_id)
    (finished,) = await _grouped(world)
    assert finished.proposal_ready, "B finished the reserved proposal"
    view = await world.content.project_change_sets.change_set_view(finished.change_set_id)
    assert [item.kind.value for item in view.diff.items] == ["artifact"]
