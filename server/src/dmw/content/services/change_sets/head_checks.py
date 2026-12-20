"""Checking a change set's head (reviews.md R-3): one run of a head at a time, and no
requested check once the change set is merged or scrapped.

Every check of a head runs through here (`CheckStart`): the one after a write, a person's
"Check this version", and the review page's own start on an unchecked head (the orchestrator's
decision of 8 Dec, within R-3). A start while a run of the same head is in progress joins that
run, so a write's check and a review opened on its head share one. The page's start also takes
the head's stored run, so several people opening one review, or a later opening, never start a
second. A run that failed stores nothing, so the next start runs again; the flights keep why
it failed, for a merge asked on that head to say. A merge asked on a head no check ran on starts
its check and waits for nothing (`start_unawaited`; R-3): the person merges once it ended. The
head is resolved once and checked as resolved, so a commit landing meanwhile never makes a
start for one head store a run of another. A write's own check still runs when a merge or scrap
landed between the write and its check: the write stands and its command must not fail after it.
Owned by one content module and event loop, as `CheckResultCache` is.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from enum import StrEnum
from functools import partial
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine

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


_KEPT_FAILURES: Final = 512
"""How many heads' last failed checks the flights remember; the oldest goes first."""

type HeadChecker = Callable[[ChangeSetId, CheckStart], Coroutine[object, object, CheckRun]]
"""The module's check of a change set's head (`ProjectChangeSetService.run_checks`)."""


@dataclass(frozen=True, slots=True)
class HeadCheckFailure:
    """Why the last check of a head could not run: the problem code and the server's sentence."""

    code: str
    message: str


class HeadCheckFlights:
    """The checks of change set heads in progress, by change set and head. A caller that
    asks for a run (no `stored`) takes only a flight that a caller asking for a run started:
    after a page's flight, which answers with the stored run or a look's run (`view`, a kept
    time-limit report included), it starts its own or joins one started so."""

    def __init__(self) -> None:
        self._pending: dict[tuple[ChangeSetId, GitObjectId], _Flight] = {}
        self._failures: dict[tuple[ChangeSetId, GitObjectId], HeadCheckFailure] = {}
        self._unawaited: set[asyncio.Task[CheckRun]] = set()
        self._checker: HeadChecker | None = None

    def attach(self, checker: HeadChecker) -> None:
        """The module's check of a head, for `start_unawaited`: a merge asked on an unchecked
        head starts it (R-3). The module attaches it once, as it builds its services."""
        self._checker = checker

    def start_unawaited(
        self, change_set_id: ChangeSetId, head: GitObjectId
    ) -> HeadCheckFailure | None:
        """Start the check of the change set's head unless one runs, as a person's request,
        and wait for nothing; why the head's last check failed, if it did."""
        key = (change_set_id, head)
        failure = self._failures.get(key)
        flight = self._pending.get(key)
        if flight is not None and not flight.task.done():
            return failure
        if self._checker is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "No check of change set heads is attached.")
        task = asyncio.create_task(self._checker(change_set_id, CheckStart.REQUESTED))
        self._unawaited.add(task)
        task.add_done_callback(partial(self._unawaited_landed, key))
        return failure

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
        self, key: tuple[ChangeSetId, GitObjectId], flight: _Flight, task: asyncio.Task[CheckRun]
    ) -> None:
        if self._pending.get(key) is flight:
            del self._pending[key]
        self._remember(key, task)

    def _unawaited_landed(
        self, key: tuple[ChangeSetId, GitObjectId], task: asyncio.Task[CheckRun]
    ) -> None:
        """Keep a failure as the head's newest, one before the check reached its flight
        included. A success is the flight's to clear, under the head it checked, which a commit
        landing meanwhile may have moved."""
        self._unawaited.discard(task)
        if not task.cancelled() and task.exception() is not None:
            self._remember(key, task)

    def _remember(self, key: tuple[ChangeSetId, GitObjectId], task: asyncio.Task[CheckRun]) -> None:
        """Keep why the head's check failed, or forget it once one ran."""
        if task.cancelled():
            return
        error = task.exception()
        if error is None:
            self._failures.pop(key, None)
            return
        self._failures.pop(key, None)
        self._failures[key] = (
            HeadCheckFailure(error.code.value.identifier, error.message)
            if isinstance(error, DmwError)
            else HeadCheckFailure(
                ErrorCode.INTERNAL_ERROR.value.identifier, "The checks stopped unexpectedly."
            )
        )
        while len(self._failures) > _KEPT_FAILURES:
            del self._failures[next(iter(self._failures))]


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
