"""The review page's check of a change set's head (reviews.md R-3): at most one check of a
head in progress, and none once a run of it is stored.

A head no check ran on blocks its merge until one has. The page starts that check by itself
for whoever may run it (the orchestrator's decision of 8 Dec, within R-3), so several people
opening one review, or one person in two tabs, must not each start a run: the first start
runs it, the others join it, and a later start finds the stored run. A run that failed stores
nothing, so the next start runs again. Owned by one content module and event loop, as
`CheckResultCache` is.
"""

from __future__ import annotations

import asyncio
from functools import partial
from typing import TYPE_CHECKING, Protocol

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.domain.project_items import CheckRun
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId
    from dmw.kernel.refs import GitObjectId


class CheckedChangeSets(Protocol):
    """What the check needs of `ProjectChangeSetService`."""

    async def project_change_set(
        self, change_set_id: ChangeSetId
    ) -> tuple[ChangeSetRecord, CollectionRecord]: ...

    async def displayed_head(
        self, record: ChangeSetRecord, collection: CollectionRecord
    ) -> GitObjectId: ...

    async def run_checks(self, change_set_id: ChangeSetId) -> CheckRun: ...


async def check_for_review(
    context: ContentContext,
    change_sets: CheckedChangeSets,
    change_set_id: ChangeSetId,
    *,
    once: bool,
) -> CheckRun:
    """Check the change set's head for its review. A merged or scrapped change set is not
    checked again: its findings stay as they were when it closed (`CONTENT_VERSION_CONFLICT`,
    as module B's `rerun_conflict_check` refuses it). `once`: the page's own start, which
    never runs a head twice; without it, a person's "Check this version" always runs."""
    record, collection = await change_sets.project_change_set(change_set_id)
    if not record.open_for_commits:
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "A merged or scrapped change set is not checked again.",
            details={"change_set_id": str(change_set_id), "state": record.state.value},
        )
    if not once:
        return await change_sets.run_checks(change_set_id)
    head = await change_sets.displayed_head(record, collection)
    return await context.head_checks.once(
        change_set_id,
        head,
        partial(context.records.check_runs.latest_for, change_set_id, head),
        partial(change_sets.run_checks, change_set_id),
    )


class HeadCheckFlights:
    """The checks of change set heads in progress, by change set and head."""

    def __init__(self) -> None:
        self._pending: dict[tuple[ChangeSetId, GitObjectId], asyncio.Task[CheckRun]] = {}

    async def once(
        self,
        change_set_id: ChangeSetId,
        head: GitObjectId,
        stored: Callable[[], Awaitable[CheckRun | None]],
        run: Callable[[], Awaitable[CheckRun]],
    ) -> CheckRun:
        """The stored run of the head, else the one in progress, else a new one. `stored` is
        asked inside the flight, so a start that arrives just after a run ended finds it."""
        key = (change_set_id, head)
        pending = self._pending.get(key)
        if pending is None:

            async def check() -> CheckRun:
                return await stored() or await run()

            pending = asyncio.create_task(check())
            self._pending[key] = pending
            pending.add_done_callback(lambda _: self._pending.pop(key, None))
        # One closed page must not cancel the check another reviewer waits for.
        return await asyncio.shield(pending)
