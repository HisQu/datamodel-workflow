"""F44, Sol S5: a snooze the log wakes reaches the person's open list, even when a comment's
list line lands while the wake is being written. Module C's real event bus, live hub and
placement service, with in-memory stand-ins for storage and reads; no database."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.events import EventBus
from dmw.kernel.ids import ProjectId, UserId
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.status_projection import ThreadProjection
from dmw.threads.domain.thread_status import ThreadDisplayStatus
from dmw.threads.events import ThreadEntryAppended, ThreadListingChanged, ThreadPlacementChanged
from dmw.threads.live.hub import LiveHub, LivePolicy
from dmw.threads.live.messages import ThreadListing
from dmw.threads.services.run_visibility import RunVisibility
from dmw.threads.services.thread_actions.placements import ThreadPlacements
from tests.threads.log_builder import LogBuilder

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Collection

    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_reads.reads import ThreadReads

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()
ADA, BEA = UserId.generate(), UserId.generate()


@dataclass
class Browser:
    sent: list[str] = field(default_factory=list)

    async def send(self, text: str) -> None:
        self.sent.append(json.loads(text)["type"])

    async def close(self) -> None:
        """Only a browser that fell behind is closed; this one reads everything."""


@dataclass
class Reads:
    """The list line as the projection has it now."""

    line: ThreadListing

    async def list_threads(
        self, project_id: ProjectId, *, reader: UserId, limit: int
    ) -> list[ThreadListing]:
        del project_id, reader, limit
        return [self.line]

    async def listing(self, thread_id: ThreadId) -> ThreadListing:
        del thread_id
        return self.line


@dataclass
class Placements:
    """Ada's snooze wakes, but only once the test lets the write finish."""

    written: asyncio.Event = field(default_factory=asyncio.Event)

    async def set_aside(self, thread_id: ThreadId, before: datetime) -> list[UserId]:
        del thread_id, before
        return [ADA]

    async def wake_snoozed(
        self, thread_id: ThreadId, at: datetime, *, only: Collection[UserId] | None = None
    ) -> list[UserId]:
        del thread_id, at, only
        await self.written.wait()
        return [ADA]

    async def return_settled(
        self, thread_id: ThreadId, at: datetime, *, only: Collection[UserId]
    ) -> list[UserId]:
        del thread_id, at, only
        return []


def _line(thread_id: ThreadId, last_entry_number: int) -> ThreadListing:
    return ThreadListing(
        thread_id=str(thread_id),
        project_id=str(PROJECT),
        title="Annotate the fictional entry",
        subject=None,
        parent=None,
        state=ThreadState.SAVED,
        host=str(ADA),
        created_at=datetime(2026, 10, 27, 11, 0, tzinfo=UTC),
        last_entry_number=last_entry_number,
        last_entry_at=datetime(2026, 10, 27, 12, last_entry_number, tzinfo=UTC),
        latest_turn_requested_at=None,
        latest_turn_finished_at=None,
        latest_person_written_at=None,
        projection=ThreadProjection(
            revision=last_entry_number,
            through_entry=last_entry_number,
            display_status=ThreadDisplayStatus.DONE,
            waited_on_status=ThreadDisplayStatus.DONE,
        ),
        can_settle=True,
        can_snooze=True,
    )


async def test_a_wake_written_after_a_comment_still_reaches_the_persons_list() -> None:
    log = LogBuilder()
    log.started(workflow=True)
    request = log.human_step("review")
    entry: ThreadEntry = log.entries[request - 1]
    reads = Reads(_line(log.thread_id, request))
    placements = Placements()
    stored = SimpleNamespace(entry=lambda: entry, at=entry.at)
    storage = SimpleNamespace(placements=placements, entries=SimpleNamespace(find=_found(stored)))
    live_view = SimpleNamespace(state=ThreadState.LIVE, host=str(ADA))

    async def load(thread_id: ThreadId) -> object:
        del thread_id
        return SimpleNamespace(view=live_view)

    context = cast(
        "ServiceContext", SimpleNamespace(storage=storage, runner=SimpleNamespace(load=load))
    )

    events = EventBus()
    hub = LiveHub(
        cast("ThreadReads", reads),
        LivePolicy(
            maximum_backfill_entries=10,
            maximum_subscriptions_per_connection=10,
            maximum_queued_messages_per_connection=10,
        ),
    )
    service = ThreadPlacements(context, RunVisibility(context.storage, None), events)
    events.subscribe(ThreadEntryAppended, service.on_entry_appended)
    events.subscribe(ThreadPlacementChanged, hub.on_placement_changed)
    events.subscribe(ThreadListingChanged, hub.on_listing_changed)
    ada, bea = Browser(), Browser()
    for browser, person in ((ada, ADA), (bea, BEA)):
        await hub.subscribe_project(hub.open(browser, person), PROJECT, 10)

    asked = asyncio.create_task(
        events.publish(
            ThreadEntryAppended(thread_id=log.thread_id, project_id=PROJECT, number=request)
        )
    )
    await asyncio.sleep(0)
    # A comment lands while the wake is being written: its list line goes out first.
    reads.line = _line(log.thread_id, request + 1)
    await events.publish(ThreadListingChanged(thread_id=log.thread_id, project_id=PROJECT))
    assert ada.sent == ["thread_list", "thread_listed"]
    placements.written.set()
    await asked

    assert ada.sent == ["thread_list", "thread_listed", "thread_placements_changed"]
    assert bea.sent == ["thread_list", "thread_listed"], "only the person whose snooze woke"


def _found(stored: object) -> Callable[[ThreadId, int], Awaitable[object]]:
    async def find(thread_id: ThreadId, number: int) -> object:
        del thread_id, number
        return stored

    return find
