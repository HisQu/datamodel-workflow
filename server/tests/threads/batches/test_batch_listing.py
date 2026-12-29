"""Spec (workflows.md, As built: batch runs, `GET /projects/{p}/batches`): a project's batches of
several documents, each group newest first by creation, then ID: the unfinished ones whole up to
the configured page, with a flag if more exist, the finished ones paged. No unfinished batch is
lost behind finished ones, a Run's own step on one document is never listed, and the reader's own
numbers count beyond the page. MongoDB, with two batches to a
page; the records are inserted as the store holds them. Fictional data only."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import BatchUnit, BatchUnitVita
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import BatchId, ProjectId, UserId
from dmw.threads.batches import BatchItemState, BatchState
from dmw.threads.batches.persistence.batches import BATCHES_COLLECTION_NAME
from dmw.threads.batches.persistence.items import ITEMS_COLLECTION_NAME
from tests.api.routes.threads.test_own_memories_routes import _SENT
from tests.content.mongo_support import mongo_test_settings
from tests.threads.batches.test_batch_record_upgrade import _pre_e4_batch
from tests.threads.support import threads_settings_toml

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
    from dmw.threads.batches import BatchListing, ProjectBatches
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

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
    before: BatchId | None = None,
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
        before=before,
    )


def _ids(lines: Sequence[BatchListing]) -> list[BatchId]:
    return [BatchId(line.batch.batch_id) for line in lines]


async def _walk(world: World, limit: int = 100) -> list[list[BatchId]]:
    """Every page of the finished ones, each before the last batch of the one read."""
    listed = await _listed(world, limit=limit)
    pages = [_ids(listed.finished)]
    while listed.more_finished:
        listed = await _listed(world, pages[-1][-1], limit=limit)
        assert not listed.restarted
        pages.append(_ids(listed.finished))
    return pages


async def _set_state(world: World, batch_id: BatchId, state: BatchState) -> None:
    batches = world.connection.document_collection(BATCHES_COLLECTION_NAME)
    assert await batches.update_one({"_id": batch_id.value}, {"$set": {"state": state.value}})


async def test_both_groups_are_cut_at_the_page_whatever_runs_of_one_document_lie_between(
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

    listed = await _listed(world)
    assert (listed.total, listed.own_running, listed.own_paused) == (12, 2, 2)
    assert (_ids(listed.unfinished), listed.more_unfinished) == ([u6, u5], True)
    assert await _walk(world) == [[f6, f5], [f4, f3], [f2, f1]]
    # `limit` cuts the finished ones only, and never raises the configured page.
    assert await _walk(world, limit=1) == [[f6], [f5], [f4], [f3], [f2], [f1]]
    assert _ids((await _listed(world, limit=1)).unfinished) == [u6, u5]
    for ended in (u1, u2, u3, u4):
        await _set_state(world, ended, BatchState.CANCELLED)
    whole = await _listed(world)
    assert (_ids(whole.unfinished), whole.more_unfinished) == ([u6, u5], False)


async def test_batches_created_at_the_same_time_are_paged_by_their_ids(world: World) -> None:
    first, second, third = [await _batch(world, 0, BatchState.COMPLETED) for _ in range(3)]
    oldest = await _batch(world, -1, BatchState.COMPLETED)  # with the newest ID
    assert await _walk(world) == [[third, second], [first, oldest]]


async def test_a_later_page_holds_older_finished_batches_whatever_arrives(world: World) -> None:
    """Before every next page one more batch is started and one more ends: the pages stay those
    of the finished ones older than the cursor, without any unfinished line."""
    f1, f2, f3, f4, f5 = [await _batch(world, m, BatchState.FAILED) for m in range(5)]
    listed = await _listed(world)
    pages = [_ids(listed.finished)]
    for minute in (10, 20):
        await _batch(world, minute)
        await _batch(world, minute + 1, BatchState.COMPLETED)
        listed = await _listed(world, pages[-1][-1])
        assert (listed.unfinished, listed.more_unfinished, listed.restarted) == ([], False, False)
        pages.append(_ids(listed.finished))
    assert pages == [[f5, f4], [f3, f2], [f1]]
    assert (listed.more_finished, listed.total, listed.own_running) == (False, 9, 2)


@pytest.mark.parametrize("change", ["retried", "deleted"])
async def test_the_finished_ones_start_again_and_say_so_once_their_cursor_is_none(
    world: World, change: str
) -> None:
    f1, f2, f3, f4 = [await _batch(world, m, BatchState.FAILED) for m in range(4)]
    assert _ids((await _listed(world, f3)).finished) == [f2, f1]
    if change == "deleted":
        stored = world.connection.document_collection(BATCHES_COLLECTION_NAME)
        assert await stored.delete_one({"_id": f3.value})
    else:
        await _set_state(world, f3, BatchState.RUNNING)

    again = await _listed(world, f3)
    assert (again.restarted, _ids(again.finished), again.more_finished) == (True, [f4, f2], True)
    assert again.unfinished == []
    assert await _walk(world) == [[f4, f2], [f1]]


async def test_a_cursor_that_is_no_batch_of_the_readers_list_is_not_found(world: World) -> None:
    reader = UserId.generate()
    await _batch(world, 0, by=reader)
    elsewhere = await _batch(world, 1, by=reader, project=ProjectId.generate())
    single = await _batch(world, 2, by=reader, units=1)
    anothers = await _batch(world, 3)
    for cursor in (elsewhere, single, anothers):
        with pytest.raises(DmwError) as refused:
            await _listed(world, cursor, reader=reader, sees_all=False)
        assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def test_a_batch_takes_more_than_one_unit_or_document(world: World) -> None:
    """#200, #209 6.1 (12 Nov): a batch is more than one document run by itself. A Run's own plan
    step on one document is no batch, however many parts the document is split into."""
    one, two = ((1, 1, 1),), ((1, 1, 1), (2, 1, 1))
    done = BatchState.COMPLETED
    single_scope = await _batch(world, 0, done, units=1)
    batches = world.connection.document_collection(BATCHES_COLLECTION_NAME)
    assert await batches.update_one({"_id": single_scope.value}, {"$unset": {"plan": ""}})
    single_plan = await _batch(world, 1, done, plan=_plan(one))
    one_in_parts = await _batch(world, 2, done, plan=_plan(((1, 1, 2), (1, 2, 2))))
    scope = await _batch(world, 3, done)
    grouped = await _batch(world, 4, done, plan=_plan(two))
    split = await _batch(world, 5, plan=_plan(((1, 1, 2),), ((1, 2, 2),)))

    listed = await _listed(world)
    lines = [*listed.unfinished, *listed.finished]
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
    assert _ids(listed.unfinished) == newest[:0:-1]
    own = (listed.own_waiting_for_human, listed.own_paused, listed.own_running)
    assert own == (2, 2, 1)


async def test_the_runs_of_all_listed_batches_are_counted_in_one_read(world: World) -> None:
    sparse = {BatchItemState.DONE: 3, BatchItemState.FAILED: 1}
    waiting = {BatchItemState.WAITING_FOR_HUMAN: 2, BatchItemState.DONE: 1}
    first = await _batch(world, 0, items=sparse)
    second = await _batch(world, 1, items=waiting)
    third = await _batch(world, 2, BatchState.COMPLETED)
    done = await _batch(world, 3, BatchState.COMPLETED, items={BatchItemState.DONE: 2})

    await world.threads.batches.storage.ensure_ready()  # creates the indexes, once
    _SENT.counting = sent = Counter[str]()
    try:
        page = await _listed(world, limit=1)
        rest = await _listed(world, done, limit=1)
    finally:
        _SENT.counting = None
    none = dict.fromkeys(BatchItemState, 0)
    counted = {
        BatchId(line.batch.batch_id): dict(line.counts.by_state)
        for listed in (page, rest)
        for line in (*listed.unfinished, *listed.finished)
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
