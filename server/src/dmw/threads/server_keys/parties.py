"""Who caused a turn, read from its Thread (PR-6, Johannes 2026-10-21).

The causer is the participant who asked for the turn (`requested_by`); else the author of
the last message the turn answers; else, for the runner's own turns (an automatic
Workflow step), the Thread's host, whose Workflow it runs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.entries import UserAuthor
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.server_keys.grants import TurnParties

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads.persistence.entries import StoredEntry


class EntryReader(Protocol):
    async def find(self, thread_id: ThreadId, number: int) -> StoredEntry | None: ...


class ThreadSettingsReader(Protocol):
    async def host_and_opt_in(self, thread_id: ThreadId) -> tuple[str, bool]:
        """The Thread's host and whether it lets its host pay for others' turns."""
        ...


async def turn_parties(
    entries: EntryReader, threads: ThreadSettingsReader, thread_id: ThreadId, request_entry: int
) -> TurnParties:
    stored = await entries.find(thread_id, request_entry)
    request = stored.entry().payload if stored is not None else None
    if not isinstance(request, TurnRequestedPayload):
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's request entry is missing.")
    host, host_pays = await threads.host_and_opt_in(thread_id)
    causer = request.requested_by
    if causer is None and request.covers:
        answered = await entries.find(thread_id, max(request.covers))
        author = answered.entry().author if answered is not None else None
        if isinstance(author, UserAuthor):
            causer = author.user_id
    return TurnParties(causer=causer or host, host=host, thread_host_pays=host_pays)
