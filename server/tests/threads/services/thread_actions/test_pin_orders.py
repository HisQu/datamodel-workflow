"""F44 with Sol: the pin order is one record per person and project, written whole, and a
pin takes its place only from an entry for its current pin. Pure and in-memory, and one
test of two orders sent at once on the disposable test MongoDB."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.threads.domain.placements import (
    MAXIMUM_PIN_ORDER,
    PinOrderEntry,
    PlacementEvent,
    active_placement,
    checked_pin_order,
    listed_placements,
    pin_order_entries,
    placed,
)
from dmw.threads.persistence.storage import ThreadsStorage
from dmw.threads.services.run_visibility import RunVisibility
from dmw.threads.services.thread_actions.placements import (
    ThreadPlacements,
)
from tests.content.mongo_support import (
    mongo_test_connection,
    mongo_test_settings,
)
from tests.threads.fictional_threads import NO_SCREENING
from tests.threads.services.thread_actions.placement_support import (
    LATER,
    NOW,
    PROJECT,
    placement_runner,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from dmw.kernel.events import EventBus
    from dmw.threads.domain.placements import ThreadPlacement
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext


def test_a_pin_takes_its_place_only_from_an_entry_for_its_current_pin() -> None:
    """T3 Code's pinOrderKey, with Sol (27 Oct): an entry names the pin it orders, by when that
    pin began. A settled Thread, a pin missing from the order, and a Thread pinned again since
    the entry was written take no place."""
    first, second, settled, unordered, again = (ThreadId.generate() for _ in range(5))
    pin = PlacementEvent.PIN
    pinned = {
        thread: placed(active_placement(thread), pin, now=NOW, snoozed_until=None)
        for thread in (first, second, settled, unordered, again)
    }
    entries = pin_order_entries([again, settled, second, first], list(pinned.values()))
    settled_now = placed(pinned[settled], PlacementEvent.SETTLE, now=LATER, snoozed_until=None)
    unpinned = placed(pinned[again], PlacementEvent.UNPIN, now=LATER, snoozed_until=None)
    pinned_again = placed(unpinned, pin, now=LATER, snoozed_until=None)
    listed = listed_placements(
        [pinned[first], pinned[second], settled_now, pinned[unordered], pinned_again], entries
    )
    assert [(entry.placement.thread_id, entry.pin_rank) for entry in listed] == [
        (first, 3),
        (second, 2),
        (settled, None),
        (unordered, None),
        (again, None),
    ]
    # A Thread not pinned when the order is written gets no entry at all.
    assert pin_order_entries([settled, first], [settled_now]) == ()


def test_a_pin_order_names_each_thread_once() -> None:
    order = [ThreadId.generate() for _ in range(3)]
    assert checked_pin_order(order) == tuple(order)
    too_many = [ThreadId.generate() for _ in range(MAXIMUM_PIN_ORDER + 1)]
    for refused in ([order[0], order[0]], too_many):
        with pytest.raises(DmwError) as raised:
            checked_pin_order(refused)
        assert raised.value.code is ErrorCode.INVALID_VALUE


class _PinStorage:
    """One person's placements and pin order in memory, with the repositories' methods the
    service calls; `order_writes` counts writes to the order record."""

    def __init__(self) -> None:
        self.placements: dict[ThreadId, ThreadPlacement] = {}
        self.order: list[PinOrderEntry] = []
        self.order_writes = 0

    async def find(self, user_id: UserId, thread_id: ThreadId) -> ThreadPlacement:
        del user_id
        return self.placements.get(thread_id, active_placement(thread_id))

    async def save(
        self,
        user_id: UserId,
        project_id: ProjectId,
        placement: ThreadPlacement,
        *,
        replacing: ThreadPlacement,
    ) -> bool:
        del user_id, project_id, replacing
        self.placements[placement.thread_id] = placement
        return True

    async def of_project(self, user_id: UserId, project_id: ProjectId) -> list[ThreadPlacement]:
        del user_id, project_id
        return list(self.placements.values())

    async def find_order(self, user_id: UserId, project_id: ProjectId) -> list[PinOrderEntry]:
        del user_id, project_id
        return list(self.order)

    async def save_order(
        self, user_id: UserId, project_id: ProjectId, entries: Sequence[PinOrderEntry]
    ) -> None:
        del user_id, project_id
        self.order = list(entries)
        self.order_writes += 1


def _pin_service(memory: _PinStorage, clock: list[datetime]) -> ThreadPlacements:
    async def publish(event: object) -> None:
        del event

    storage = SimpleNamespace(
        placements=SimpleNamespace(
            find=memory.find, save=memory.save, of_project=memory.of_project
        ),
        pin_orders=SimpleNamespace(find=memory.find_order, save=memory.save_order),
    )
    context = cast(
        "ServiceContext",
        SimpleNamespace(
            storage=storage, now=lambda: clock[0], runner=placement_runner(SimpleNamespace())
        ),
    )
    return ThreadPlacements(
        context,
        RunVisibility(context.storage, None),
        cast("EventBus", SimpleNamespace(publish=publish)),
    )


def _records(*threads: ThreadId) -> dict[ThreadId, ThreadRecord]:
    return {
        thread: cast("ThreadRecord", SimpleNamespace(thread_id=thread, project_id=PROJECT))
        for thread in threads
    }


async def _ranks(service: ThreadPlacements, user: UserId) -> dict[ThreadId, int | None]:
    return {
        listed.placement.thread_id: listed.pin_rank
        for listed in await service.of_project(user, PROJECT)
    }


@pytest.mark.asyncio
async def test_unpinning_writes_nothing_to_the_order_so_a_newer_order_stays() -> None:
    """Sol P1 (27 Oct): a cleanup of the order after an unpin, landing late, erased the order
    sent after the Thread was pinned again. Unpinning now leaves the order record alone; the
    entry for the old pin is simply ignored."""
    memory, clock = _PinStorage(), [NOW]
    service = _pin_service(memory, clock)
    user, a, b = UserId.generate(), ThreadId.generate(), ThreadId.generate()
    records = _records(a, b)
    for thread in (a, b):
        await service.place(user, records[thread], PlacementEvent.PIN, snoozed_until=None)
    await service.order_pins(user, PROJECT, [b, a])
    clock[0] = NOW + timedelta(minutes=1)
    await service.place(user, records[a], PlacementEvent.UNPIN, snoozed_until=None)
    assert memory.order_writes == 1, "unpinning doesn't touch the order"
    clock[0] = NOW + timedelta(minutes=2)
    await service.place(user, records[a], PlacementEvent.PIN, snoozed_until=None)
    assert await _ranks(service, user) == {a: None, b: 0}, "pinned again, it starts with no place"
    await service.order_pins(user, PROJECT, [a, b])
    assert await _ranks(service, user) == {a: 0, b: 1}


@pytest.mark.asyncio
async def test_a_stale_order_gives_no_place_to_a_pin_made_after_it() -> None:
    """Sol P2 (27 Oct): an order sent from a stale tab after an unpin restored the old place
    when the Thread was pinned again. Its entry named no current pin, so it is left out."""
    memory, clock = _PinStorage(), [NOW]
    service = _pin_service(memory, clock)
    user, a, b = UserId.generate(), ThreadId.generate(), ThreadId.generate()
    records = _records(a, b)
    for thread in (a, b):
        await service.place(user, records[thread], PlacementEvent.PIN, snoozed_until=None)
    clock[0] = NOW + timedelta(minutes=1)
    await service.place(user, records[a], PlacementEvent.UNPIN, snoozed_until=None)
    # Sent from a tab that still shows the Thread pinned.
    await service.order_pins(user, PROJECT, [a, b])
    clock[0] = NOW + timedelta(minutes=2)
    await service.place(user, records[a], PlacementEvent.PIN, snoozed_until=None)
    assert await _ranks(service, user) == {a: None, b: 0}


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_two_pin_orders_sent_at_once_end_as_one_of_them(tmp_path: Path) -> None:
    """Sol (27 Oct): per-pin writes of two orders sent at once could end as neither. The order is
    one record written whole: one of them wins entirely, each entry with its pin."""
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        storage = ThreadsStorage(connection, NO_SCREENING)
        await storage.ensure_ready()
        ada, bea = UserId.generate(), UserId.generate()
        for _ in range(3):
            pin = placed(
                active_placement(ThreadId.generate()),
                PlacementEvent.PIN,
                now=NOW,
                snoozed_until=None,
            )
            await storage.placements.save(
                ada, PROJECT, pin, replacing=active_placement(pin.thread_id)
            )
        stored = await storage.placements.of_project(ada, PROJECT)
        a, b, c = (placement.thread_id for placement in stored)
        forwards = pin_order_entries([a, b, c], stored)
        backwards = pin_order_entries([c, b, a], stored)
        await asyncio.gather(
            storage.pin_orders.save(ada, PROJECT, forwards),
            storage.pin_orders.save(ada, PROJECT, backwards),
        )
        found = tuple(await storage.pin_orders.find(ada, PROJECT))
        assert found in (forwards, backwards)
        listed = listed_placements(stored, found)
        assert {entry.pin_rank for entry in listed} == {0, 1, 2}, "the stored pins match"
        assert await storage.pin_orders.find(bea, PROJECT) == []
