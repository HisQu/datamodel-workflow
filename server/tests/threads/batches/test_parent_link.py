"""Spec (E4, design note I2; Sol r1 S5): a batch a step runs holds that step turn's claim.
The link moves only to a newer claim, whichever turn holds it: fencing tokens only grow, so a
stalled holder of an earlier run of the step never takes the batch back. MongoDB."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.ids import ThreadId, TurnId
from dmw.threads.batches.domain.parent import ParentStep
from dmw.threads.batches.persistence.batches import StoredBatch
from tests.threads.batches.test_batch_record_upgrade import _pre_e4_batch

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

_RUN: Final = str(ThreadId.generate())
_FIRST_TURN: Final = str(TurnId.generate())
_RERUN_TURN: Final = str(TurnId.generate())


async def test_a_parent_link_moves_only_to_a_newer_claim(world: World) -> None:
    batches = world.threads.batches.storage.batches
    await world.threads.batches.storage.ensure_ready()
    document = {**_pre_e4_batch(), "thread_settings": world.settings().model_dump(mode="json")}
    batch_id = (await batches.insert(StoredBatch.from_document(document))).batch_id
    now = datetime.now(UTC)

    first = await batches.link_parent(
        batch_id, ParentStep(thread_id=_RUN, turn_id=_FIRST_TURN, token=3), now=now
    )
    assert first is not None
    rerun = ParentStep(thread_id=_RUN, turn_id=_RERUN_TURN, token=7)
    assert await batches.link_parent(batch_id, rerun, now=now) is not None

    stalled = ParentStep(thread_id=_RUN, turn_id=_FIRST_TURN, token=5)
    assert await batches.link_parent(batch_id, stalled, now=now) is None, (
        "an older claim of an earlier run never takes the batch back"
    )
    found = await batches.find(batch_id)
    assert found is not None
    assert found.parent == rerun
    assert await batches.link_parent(batch_id, rerun, now=now) is not None, (
        "the holder links again with its own claim"
    )
