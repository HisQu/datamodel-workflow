"""A placement is written only over the row as its writer read it (Sol r5, a lost update): a
wake that lands between an unpin's read and its write is not undone. The writer reads again
and decides anew, once; a second change meanwhile is a conflict. Fictional data only."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.threads.domain.placements import (
    PlacementEvent,
    PlacementState,
    ThreadPlacement,
    active_placement,
    placed,
)
from dmw.threads.persistence.storage import ThreadsStorage
from dmw.threads.services.run_visibility import RunVisibility
from dmw.threads.services.thread_actions.placements import ThreadPlacements
from dmw.threads.services.thread_actions.settling import RunSettling
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.threads.fictional_threads import NO_SCREENING
from tests.threads.services.thread_actions.placement_support import (
    LATER,
    NOW,
    PROJECT,
    placement_runner,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.events import EventBus
    from dmw.threads.persistence.placements import PlacementRepository
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_control import Hosting

WAKE_AT = NOW + timedelta(minutes=30)


def _pinned_and_snoozed(thread: ThreadId) -> ThreadPlacement:
    pinned = placed(active_placement(thread), PlacementEvent.PIN, now=NOW, snoozed_until=None)
    return placed(pinned, PlacementEvent.SNOOZE, now=NOW, snoozed_until=LATER)


def _service(placements: object) -> ThreadPlacements:
    async def publish(event: object) -> None:
        del event

    context = cast(
        "ServiceContext",
        SimpleNamespace(
            storage=SimpleNamespace(placements=placements),
            now=lambda: WAKE_AT + timedelta(minutes=1),
            runner=placement_runner(SimpleNamespace(open_turn=None, open_human_step=None)),
        ),
    )
    return ThreadPlacements(
        context,
        RunVisibility(context.storage, None),
        cast("EventBus", SimpleNamespace(publish=publish)),
    )


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_an_unpin_read_before_a_wake_does_not_put_the_snooze_back(tmp_path: Path) -> None:
    """Sol r5's case: an unpin reads a pinned, snoozed placement; work starting wakes the
    snooze before the unpin writes. The write over the row as read fails, so the unpin reads
    the woken placement again and unpins that: the Thread stays woken."""
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        storage = ThreadsStorage(connection, NO_SCREENING)
        await storage.ensure_ready()
        person, thread = UserId.generate(), ThreadId.generate()
        repository = storage.placements
        snoozed = _pinned_and_snoozed(thread)
        assert await repository.save(person, PROJECT, snoozed, replacing=active_placement(thread))

        # At the row: a write over the placement as read before the wake writes nothing.
        unpinned = placed(snoozed, PlacementEvent.UNPIN, now=NOW, snoozed_until=None)
        assert await repository.wake_snoozed(thread, WAKE_AT) == [person]
        assert not await repository.save(person, PROJECT, unpinned, replacing=snoozed)
        woken = await repository.find(person, thread)
        assert (woken.state, woken.pinned_at) == (PlacementState.WOKE, NOW)

        # Through the service: the wake lands between the unpin's read and its write.
        assert await repository.save(person, PROJECT, snoozed, replacing=woken)
        reads = 0
        find = repository.find

        async def read_then_wake(user_id: UserId, thread_id: ThreadId) -> ThreadPlacement:
            nonlocal reads
            read = await find(user_id, thread_id)
            reads += 1
            if reads == 1:
                await repository.wake_snoozed(thread, WAKE_AT)
            return read

        placements = SimpleNamespace(find=read_then_wake, save=repository.save)
        record = cast("ThreadRecord", SimpleNamespace(thread_id=thread, project_id=PROJECT))
        result = await _service(placements).place(
            person, record, PlacementEvent.UNPIN, snoozed_until=None
        )
        stored = await repository.find(person, thread)
        assert reads == 2, "it read again after the wake"
        assert (result.state, result.pinned_at) == (PlacementState.WOKE, None)
        assert stored == result


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_write_reads_its_row_as_it_is_never_a_stale_absent_one(tmp_path: Path) -> None:
    """A writer that read no row (the active placement) inserts only if there still is none,
    and deletes a row only as it read it."""
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        storage = ThreadsStorage(connection, NO_SCREENING)
        await storage.ensure_ready()
        repository: PlacementRepository = storage.placements
        person, thread = UserId.generate(), ThreadId.generate()
        active = active_placement(thread)
        pinned = placed(active, PlacementEvent.PIN, now=NOW, snoozed_until=None)
        settled = placed(active, PlacementEvent.SETTLE, now=NOW, snoozed_until=None)

        assert await repository.save(person, PROJECT, pinned, replacing=active)
        assert not await repository.save(person, PROJECT, settled, replacing=active)
        assert not await repository.save(person, PROJECT, active, replacing=settled)
        assert await repository.find(person, thread) == pinned
        assert await repository.save(person, PROJECT, active, replacing=pinned)
        assert await repository.find(person, thread) == active
        assert await repository.save(person, ProjectId.generate(), active, replacing=active), (
            "nothing stored, nothing to write"
        )


@pytest.mark.asyncio
async def test_a_placement_changed_twice_meanwhile_is_a_conflict() -> None:
    """One read again, then the person tries again: no retry loop."""
    thread = ThreadId.generate()
    saves = 0

    async def find(user_id: UserId, thread_id: ThreadId) -> ThreadPlacement:
        del user_id
        return active_placement(thread_id)

    async def save(*written: object, replacing: object) -> bool:
        del written, replacing
        nonlocal saves
        saves += 1
        return False

    record = cast("ThreadRecord", SimpleNamespace(thread_id=thread, project_id=PROJECT))
    with pytest.raises(DmwError) as conflict:
        await _service(SimpleNamespace(find=find, save=save)).place(
            UserId.generate(), record, PlacementEvent.PIN, snoozed_until=None
        )
    assert conflict.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert saves == 2


_RUN: Final = ThreadId.generate()
_ACTIVE: Final = active_placement(_RUN)
_SETTLED: Final = placed(_ACTIVE, PlacementEvent.SETTLE, now=NOW, snoozed_until=None)
_SETTLED_AGAIN: Final = placed(_ACTIVE, PlacementEvent.SETTLE, now=LATER, snoozed_until=None)
_PINNED: Final = placed(_SETTLED, PlacementEvent.PIN, now=LATER, snoozed_until=None)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("before", "meanwhile", "stays"),
    [
        pytest.param(_SETTLED, None, None, id="settled: it comes back"),
        pytest.param(_SETTLED, _SETTLED_AGAIN, _SETTLED_AGAIN, id="settled anew meanwhile"),
        pytest.param(_SETTLED, _PINNED, _PINNED, id="pinned meanwhile"),
        pytest.param(_ACTIVE, _SETTLED, _SETTLED, id="settled only meanwhile"),
        pytest.param(_ACTIVE, None, _ACTIVE, id="never settled"),
    ],
)
async def test_reopen_undoes_the_settle_it_found_and_nothing_its_host_did_meanwhile(
    before: ThreadPlacement, meanwhile: ThreadPlacement | None, stays: ThreadPlacement | None
) -> None:
    """T-5: Reopen takes the Run out of the Settled it was in when the host pressed it. Between
    its log entry and that write the host may act elsewhere, and settle it again: that newer
    act stands (review of 26 Dec, I1). `stays`: the row it leaves; `None`, back in the list."""
    person = UserId.generate()
    row = before

    async def find(user_id: UserId, thread_id: ThreadId) -> ThreadPlacement:
        assert (user_id, thread_id) == (person, _RUN)
        return row

    async def save(
        user_id: UserId,
        project_id: ProjectId,
        placement: ThreadPlacement,
        *,
        replacing: ThreadPlacement,
    ) -> bool:
        nonlocal row
        assert (user_id, project_id) == (person, PROJECT)
        if replacing != row:
            return False
        row = placement
        return True

    async def reopen(thread_id: ThreadId, actor: UserId) -> None:
        nonlocal row
        assert (thread_id, actor) == (_RUN, person)
        row = meanwhile or row

    settling = RunSettling(
        cast("Hosting", SimpleNamespace(reopen=reopen)),
        _service(SimpleNamespace(find=find, save=save)),
    )
    await settling.reopen(
        person, cast("ThreadRecord", SimpleNamespace(thread_id=_RUN, project_id=PROJECT))
    )
    if stays is None:
        assert (row.state, row.settled_at) == (PlacementState.ACTIVE, None)
    else:
        assert row == stays
