"""Checking a change set's head (reviews.md R-3): one run of a head at a time, and no
requested check once the change set is merged or scrapped.

Every check of a head runs through here (`CheckStart`): the one after a write, a person's
"Check this version", and the review page's own start on an unchecked head (the orchestrator's
decision of 8 Dec, within R-3). A start while a run of the same head is in progress joins that
run, so a write's check and a review opened on its head share one. The page's start also takes
the head's stored run, so several people opening one review, or a later opening, never start a
second. A run that failed stores nothing, so the next start runs again. The head is resolved
once and checked as resolved, so a commit landing meanwhile never makes a start for one head
store a run of another. A write's own check still runs when a merge or scrap landed between the
write and its check: the write stands and its command must not fail after it. Owned by one
content module and event loop, as `CheckResultCache` is.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from enum import StrEnum
from functools import partial
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.domain.project_items import CheckRun
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId
    from dmw.kernel.refs import GitObjectId


class CheckStart(StrEnum):
    """Who starts a check of a head, which decides what it may do."""

    AFTER_WRITE = "after_write"
    """A write's own check of the head it left; runs whatever the change set's state."""
    REQUESTED = "requested"
    """A person's or an agent's request; refused once the change set is closed."""
    REVIEW_OPEN = "review_open"
    """The review page's own start; as `REQUESTED`, and takes the head's stored run."""


def require_open_for_checks(record: ChangeSetRecord) -> None:
    """`CONTENT_VERSION_CONFLICT` for a merged or scrapped change set: its findings stay as
    they were when it closed, as module B's `rerun_conflict_check` refuses it."""
    if not record.open_for_commits:
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "A merged or scrapped change set is not checked again.",
            details={"change_set_id": str(record.change_set_id), "state": record.state.value},
        )


async def check_head(
    context: ContentContext,
    record: ChangeSetRecord,
    head: GitObjectId,
    check: Callable[[GitObjectId], Awaitable[CheckRun]],
    start: CheckStart,
) -> CheckRun:
    """`check` of `head`, joining a run of it in progress; the page's start takes its stored
    run first."""
    if start is not CheckStart.AFTER_WRITE:
        require_open_for_checks(record)
    change_set_id = record.change_set_id
    once = start is CheckStart.REVIEW_OPEN
    stored = partial(context.records.check_runs.latest_for, change_set_id, head) if once else None
    return await context.head_checks.join(change_set_id, head, partial(check, head), stored)


class HeadCheckFlights:
    """The checks of change set heads in progress, by change set and head. A caller that
    asks for a run (no `stored`) takes only a flight that a caller asking for a run started:
    after a page's flight, which answers with the stored run or a look's run (`view`, a kept
    time-limit report included), it starts its own or joins one started so."""

    def __init__(self) -> None:
        self._pending: dict[tuple[ChangeSetId, GitObjectId], _Flight] = {}

    async def join(
        self,
        change_set_id: ChangeSetId,
        head: GitObjectId,
        run: Callable[[], Awaitable[CheckRun]],
        stored: Callable[[], Awaitable[CheckRun | None]] | None,
    ) -> CheckRun:
        """The run of the head in progress, else `stored`'s run, else a new one. `stored` is
        asked inside the flight, so a start that arrives just after a run ended finds it."""
        key = (change_set_id, head)
        flight = self._pending.get(key)
        if flight is None or flight.task.done():
            flight = self._start(key, run, stored)
        # One closed page must not cancel the check another reviewer waits for.
        found = await asyncio.shield(flight.task)
        if flight.asked or stored is not None:
            return found
        # This caller asked for a run and joined a page's flight.
        flight = self._pending.get(key)
        if flight is None or not flight.asked:
            flight = self._start(key, run, None)
        return await asyncio.shield(flight.task)

    def _start(
        self,
        key: tuple[ChangeSetId, GitObjectId],
        run: Callable[[], Awaitable[CheckRun]],
        stored: Callable[[], Awaitable[CheckRun | None]] | None,
    ) -> _Flight:
        flight = _Flight(asyncio.create_task(_flight(run, stored)), asked=stored is None)
        self._pending[key] = flight
        flight.task.add_done_callback(partial(self._landed, key, flight))
        return flight

    def _landed(
        self, key: tuple[ChangeSetId, GitObjectId], flight: _Flight, _: asyncio.Task[CheckRun]
    ) -> None:
        if self._pending.get(key) is flight:
            del self._pending[key]


@dataclass(frozen=True, slots=True)
class _Flight:
    task: asyncio.Task[CheckRun]
    asked: bool
    """Whether a caller that asked for a run started it: it runs the checks as asked, never
    answering with a stored run or a look's."""


async def _flight(
    run: Callable[[], Awaitable[CheckRun]],
    stored: Callable[[], Awaitable[CheckRun | None]] | None,
) -> CheckRun:
    if stored is not None and (found := await stored()) is not None:
        return found
    return await run()
