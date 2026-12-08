"""Checking a change set's head (reviews.md R-3): one run of a head at a time, and no check
once the change set is merged or scrapped.

Every check of a head runs through here: the one after a commit, a person's "Check this
version", and the review page's own start on an unchecked head (the orchestrator's decision of
8 Dec, within R-3). A start while a run of the same head is in progress joins that run, so a
commit's check and a review opened on its head share one. The page's start (`once`) also takes
the head's stored run, so several people opening one review, or a later opening, never start a
second. A run that failed stores nothing, so the next start runs again. The head is resolved
once and checked as resolved, so a commit landing meanwhile never makes a start for one head
store a run of another. Owned by one content module and event loop, as `CheckResultCache` is.
"""

from __future__ import annotations

import asyncio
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
    *,
    once: bool,
) -> CheckRun:
    """`check` of `head`, joining a run of it in progress; with `once`, its stored run first."""
    require_open_for_checks(record)
    change_set_id = record.change_set_id
    stored = partial(context.records.check_runs.latest_for, change_set_id, head) if once else None
    return await context.head_checks.join(change_set_id, head, partial(check, head), stored)


class HeadCheckFlights:
    """The checks of change set heads in progress, by change set and head."""

    def __init__(self) -> None:
        self._pending: dict[tuple[ChangeSetId, GitObjectId], asyncio.Task[CheckRun]] = {}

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
        pending = self._pending.get(key)
        if pending is None:

            async def check() -> CheckRun:
                return (await stored() if stored is not None else None) or await run()

            pending = asyncio.create_task(check())
            self._pending[key] = pending
            pending.add_done_callback(lambda _: self._pending.pop(key, None))
        # One closed page must not cancel the check another reviewer waits for.
        return await asyncio.shield(pending)
