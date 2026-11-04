"""Removing one Run while the server serves, unless what its caller checks keeps it.

Each Run is closed first, by a conditional append on the last entry its check read
(`Hosting.close`): an entry that landed since voids the close, and once closed, a writer that
checks the Run's state refuses. Then the caller's check runs again under the Run's own lock
(`Runner.locks`), which messages, pins and turn requests take for their check and their write
too, and the Run is removed under it (`RunRecords.remove`). What does not take that lock, and
reads the Run before its removal and writes after the last check, within milliseconds, is not
seen (the window the orchestrator put to Johannes on 2 Nov).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.lifecycles import ThreadState

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.kernel.ids import ThreadId, UserId
    from dmw.threads.run_removal.persistence.records import RunRecords
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_control import Hosting


@final
class RunRemoval:
    __slots__ = ("_context", "_hosting", "_records")

    def __init__(self, context: ServiceContext, *, records: RunRecords, hosting: Hosting) -> None:
        self._context = context
        self._records = records
        self._hosting = hosting

    async def remove_unless_kept[KeptT](
        self,
        thread_id: ThreadId,
        actor: UserId,
        *,
        kept_by: Callable[[], Awaitable[KeptT]],
        keeps: Callable[[KeptT], bool],
    ) -> KeptT | None:
        """`None` once the Run is removed; what `kept_by` found otherwise. `actor` administers
        the Run's project. A Run whose close met an entry written since keeps, with what
        `kept_by` finds then: the next call looks again."""
        context = self._context
        if await context.storage.threads.find(thread_id) is not None:
            loaded = await context.runner.load(thread_id)
            found = await kept_by()
            if keeps(found):
                return found
            if loaded.view.state is not ThreadState.CLOSED:
                try:
                    await self._hosting.close(
                        thread_id,
                        actor,
                        actor_administers_project=True,
                        expected_last_entry=loaded.view.last_number,
                    )
                except DmwError as error:
                    if error.code is not ErrorCode.THREAD_LOG_CONFLICT:
                        raise
                    return await kept_by()
        async with context.runner.locks.held(thread_id):
            found = await kept_by()
            if keeps(found):
                return found
            await self._records.remove(thread_id)
        return None
