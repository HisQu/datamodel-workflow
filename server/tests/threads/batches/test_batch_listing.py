"""Spec (workflows.md, As built: batch runs, `GET /projects/{p}/batches`): a project's batches of
several documents in two groups, unfinished and finished, each newest first by creation, then ID,
and paged. No unfinished batch is lost behind newer ones, a Run's own step on one document is
never listed, and the reader's own numbers count beyond the page. MongoDB, with two batches to a
page; the records are inserted as the store holds them. Fictional data only."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import BatchUnit, BatchUnitVita
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import BatchId, ProjectId, UserId
from dmw.threads.batches import BatchGroup, BatchItemState, BatchState
from dmw.threads.batches.persistence.batches import BATCHES_COLLECTION_NAME
from dmw.threads.batches.persistence.items import ITEMS_COLLECTION_NAME
from tests.api.routes.threads.test_own_memories_routes import _SENT
from tests.content.mongo_support import mongo_test_settings
from tests.threads.batches.test_batch_record_upgrade import _pre_e4_batch
from tests.threads.support import threads_settings_toml

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
    from dmw.threads.batches import ProjectBatches
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

UNFINISHED, FINISHED = BatchGroup.UNFINISHED, BatchGroup.FINISHED
_START: Final = datetime(2026, 11, 1, tzinfo=UTC)


@pytest.fixture
def threads_settings(tmp_path: Path) -> DmwSettings:
    two_a_page = "[threads]\nmaximum_entries_per_page = 2\n"
    toml = threads_settings_toml().replace("[threads]\n", two_a_page, 1)
    return mongo_test_settings(tmp_path, extra_configuration=toml)


async def _batch(
    world: World,
    minute: int,
    state: BatchState = BatchState.RUNNING,
    *,
    units: int = 2,
    plan: list[BatchUnit] | None = None,
    by: UserId | None = None,
    project: ProjectId | None = None,
    items: dict[BatchItemState, int] | None = None,
) -> BatchId:
    """A batch created at `minute`, of two scope units unless it says otherwise."""
    batch_id = BatchId.generate()
    stored = _pre_e4_batch() | {
        "_id": batch_id.value,
        "project_id": (project or world.project_id).value,
        "created_by": (by or world.host).value,
        "created_at": _START + timedelta(minutes=minute),
        "thread_settings": world.settings().model_dump(mode="json"),
        "assemblies": [],
        "unit_count": units if plan is None else len(plan),
        "plan": None if plan is None else {"units": [unit.model_dump() for unit in plan]},
        "state": state.value,
    }
    await world.connection.document_collection(BATCHES_COLLECTION_NAME).insert_one(stored)
    states = [state.value for state, count in (items or {}).items() for _ in range(count)]
    await world.connection.document_collection(ITEMS_COLLECTION_NAME).insert_many(
        [
            {"_id": f"{batch_id}#{index}", "batch_id": batch_id.value, "index": index, "state": of}
            for index, of in enumerate(states)
        ]
    )
    return batch_id


def _plan(*units: tuple[tuple[int, int, int], ...]) -> list[BatchUnit]:
    """A reviewed plan's units, each its (document, part, parts); a list reads no more of it."""
    document = "0192f0c1-0000-7000-8000-00000000000{}@" + "a" * 40
    return [
        BatchUnit(
            unit=f"u{number}",
            vitae=tuple(
                BatchUnitVita(
                    vita=document.format(of),
                    head=document.format(of) + "#head.1",
                    regests=(),
                    part=part,
                    parts=parts,
                )
                for of, part, parts in unit
            ),
            depends_on=(),
            estimated_tokens=10,
            reason="fictional",
        )
        for number, unit in enumerate(units)
    ]


async def _listed(
    world: World,
    after: tuple[BatchGroup, BatchId] | None = None,
    *,
    limit: int = 100,
    reader: UserId | None = None,
    sees_all: bool = True,
) -> ProjectBatches:
    return await world.threads.batches.reads.list_of_project(
        world.project_id,
        reader=reader or world.host,
        sees_all=sees_all,
        limit=limit,
        after=after,
    )


def _ids(listed: ProjectBatches, group: BatchGroup) -> list[BatchId]:
    return [BatchId(line.batch.batch_id) for line in listed.pages[group]]


async def _walk(world: World, group: BatchGroup, limit: int = 100) -> list[list[BatchId]]:
    """Every page of one group, each after the last batch of the one before it."""
    listed = await _listed(world, limit=limit)
    pages = [_ids(listed, group)]
    while listed.older[group]:
        listed = await _listed(world, (group, pages[-1][-1]), limit=limit)
        pages.append(_ids(listed, group))
    return pages


async def _set_state(world: World, batch_id: BatchId, state: BatchState) -> None:
    batches = world.connection.document_collection(BATCHES_COLLECTION_NAME)
    assert await batches.update_one({"_id": batch_id.value}, {"$set": {"state": state.value}})


async def test_each_group_is_whole_across_its_pages_whatever_runs_of_one_document_lie_between(
    world: World,
) -> None:
    unfinished, finished = [], []
    states = zip(
        (BatchState.PLANNED, BatchState.RUNNING, BatchState.PAUSED) * 2,
        (BatchState.COMPLETED, BatchState.FAILED, BatchState.CANCELLED) * 2,
        strict=True,
    )
    for hour, (open_state, final_state) in enumerate(states):
        unfinished.append(await _batch(world, hour * 60, open_state))
        finished.append(await _batch(world, hour * 60 + 1, final_state))
        for minute in range(2, 5):
            await _batch(world, hour * 60 + minute, open_state, units=1)
            await _batch(world, hour * 60 + minute, final_state, units=1)
    u1, u2, u3, u4, u5, u6 = unfinished
    f1, f2, f3, f4, f5, f6 = finished

    assert (await _listed(world)).total == 12
    assert await _walk(world, UNFINISHED) == [[u6, u5], [u4, u3], [u2, u1]]
    assert await _walk(world, FINISHED) == [[f6, f5], [f4, f3], [f2, f1]]
    # `limit` cuts the finished ones only, and never raises the configured page.
    assert await _walk(world, FINISHED, limit=1) == [[f6], [f5], [f4], [f3], [f2], [f1]]
    assert await _walk(world, UNFINISHED, limit=1) == [[u6, u5], [u4, u3], [u2, u1]]


async def test_batches_created_at_the_same_time_are_paged_by_their_ids(world: World) -> None:
    first, second, third = [await _batch(world, 0) for _ in range(3)]
    assert await _walk(world, UNFINISHED) == [[third, second], [first]]


async def test_a_batch_that_changes_group_between_two_pages_is_in_one_of_them(
    world: World,
) -> None:
    """Every answer holds the other group from its newest, so a batch that left the group being
    paged stands there, in the place its creation gives it."""
    u1, u2, u3, u4 = [await _batch(world, minute) for minute in range(4)]
    f1, f2, f3, f4 = [await _batch(world, m, BatchState.FAILED) for m in range(-10, -6)]

    assert _ids(await _listed(world), UNFINISHED) == [u4, u3]
    await _set_state(world, u2, BatchState.COMPLETED)
    after_finish = await _listed(world, (UNFINISHED, u3))
    assert _ids(after_finish, UNFINISHED) == [u1]
    assert _ids(after_finish, FINISHED) == [u2, f4]
    assert after_finish.older == {UNFINISHED: False, FINISHED: True}

    await _set_state(world, f2, BatchState.RUNNING)
    for open_batch in (u4, u3):
        await _set_state(world, open_batch, BatchState.CANCELLED)
    after_retry = await _listed(world, (FINISHED, f4))
    assert _ids(after_retry, FINISHED) == [f3, f1]
    assert _ids(after_retry, UNFINISHED) == [u1, f2]
    assert after_retry.total == 8


@pytest.mark.parametrize("change", ["left its group", "deleted"])
async def test_a_group_starts_again_at_its_newest_once_its_cursor_is_gone(
    world: World, change: str
) -> None:
    batches = [await _batch(world, minute) for minute in range(4)]
    assert _ids(await _listed(world, (UNFINISHED, batches[2])), UNFINISHED) == batches[1::-1]
    if change == "deleted":
        stored = world.connection.document_collection(BATCHES_COLLECTION_NAME)
        assert await stored.delete_one({"_id": batches[2].value})
    else:
        await _set_state(world, batches[2], BatchState.COMPLETED)

    again = await _listed(world, (UNFINISHED, batches[2]))
    assert _ids(again, UNFINISHED) == [batches[3], batches[1]]
    assert again.older[UNFINISHED]


async def test_a_cursor_that_is_no_batch_of_the_readers_list_is_not_found(world: World) -> None:
    reader = UserId.generate()
    await _batch(world, 0, by=reader)
    elsewhere = await _batch(world, 1, by=reader, project=ProjectId.generate())
    single = await _batch(world, 2, by=reader, units=1)
    anothers = await _batch(world, 3)
    for cursor in (elsewhere, single, anothers):
        with pytest.raises(DmwError) as refused:
            await _listed(world, (UNFINISHED, cursor), reader=reader, sees_all=False)
        assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def test_a_batch_takes_more_than_one_unit_or_document(world: World) -> None:
    """#200, #209 6.1 (12 Nov): a batch is more than one document run by itself. A Run's own plan
    step on one document is no batch, however many parts the document is split into."""
    one, two = ((1, 1, 1),), ((1, 1, 1), (2, 1, 1))
    done = BatchState.COMPLETED
    single_scope = await _batch(world, 0, done, units=1)
    single_plan = await _batch(world, 1, done, plan=_plan(one))
    one_in_parts = await _batch(world, 2, done, plan=_plan(((1, 1, 2), (1, 2, 2))))
    scope = await _batch(world, 3, done)
    grouped = await _batch(world, 4, done, plan=_plan(two))
    split = await _batch(world, 5, plan=_plan(((1, 1, 2),), ((1, 2, 2),)))

    listed = await _listed(world)
    lines = [line for group in BatchGroup for line in listed.pages[group]]
    documents = {BatchId(line.batch.batch_id): line.document_count for line in lines}
    assert documents == {split: 1, grouped: 2, scope: None}
    assert listed.total == 3
    assert documents.keys().isdisjoint({single_scope, single_plan, one_in_parts})


async def test_the_readers_own_numbers_count_every_unfinished_batch_of_theirs(
    world: World,
) -> None:
    """Also those no page holds, and never another person's; each number for itself."""
    other = UserId.generate()
    waiting = {BatchItemState.WAITING_FOR_HUMAN: 2, BatchItemState.DONE: 1}
    await _batch(world, 0, BatchState.RUNNING, items=waiting)
    await _batch(world, 1, BatchState.PAUSED, items=waiting)
    await _batch(world, 2, BatchState.PAUSED)
    await _batch(world, 3, BatchState.PLANNED, items={BatchItemState.PENDING: 2})
    await _batch(world, 4, BatchState.RUNNING, units=1, items=waiting)
    newest = [await _batch(world, 5 + n, by=other, items=waiting) for n in range(3)]

    listed = await _listed(world)
    assert _ids(listed, UNFINISHED) == newest[:0:-1]
    own = (listed.own_waiting_for_human, listed.own_paused, listed.own_running)
    assert own == (2, 2, 1)


async def test_the_runs_of_all_listed_batches_are_counted_in_one_read(world: World) -> None:
    sparse = {BatchItemState.DONE: 3, BatchItemState.FAILED: 1}
    waiting = {BatchItemState.WAITING_FOR_HUMAN: 2, BatchItemState.DONE: 1}
    first = await _batch(world, 0, items=sparse)
    second = await _batch(world, 1, items=waiting)
    third = await _batch(world, 2, BatchState.PLANNED)
    done = await _batch(world, 3, BatchState.COMPLETED, items={BatchItemState.DONE: 2})

    _SENT.counting = sent = Counter[str]()
    try:
        page = await _listed(world)
        rest = await _listed(world, (UNFINISHED, second))
    finally:
        _SENT.counting = None
    none = dict.fromkeys(BatchItemState, 0)
    counted = {
        BatchId(line.batch.batch_id): dict(line.counts.by_state)
        for listed in (page, rest)
        for group in BatchGroup
        for line in listed.pages[group]
    }
    assert counted == {
        first: none | sparse,
        second: none | waiting,
        third: none,
        done: none | {BatchItemState.DONE: 2},
    }
    items = world.threads.batches.storage.items
    assert counted == {batch_id: await items.counts(batch_id) for batch_id in counted}
    # Two answers: each reads the list, the plans' documents and the counts once.
    assert sent == {"find threads_batches": 4, "aggregate threads_batch_items": 2}
