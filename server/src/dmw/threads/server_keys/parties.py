"""Who caused a turn, and in which project, read from its Thread (PR-6, Johannes 2026-10-21).

The causer is the participant who asked for the turn (`requested_by`); else the author of
the last message the turn answers; else, for the runner's own turns (an automatic
Workflow step), the Thread's host, whose Workflow it runs. The causer pays: the turn runs
on the server's keys only if they may use them in the Thread's project (MA-C4).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.entries import UserAuthor
from dmw.threads.domain.turn_entries import TurnRequestedPayload

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId, ThreadId
    from dmw.threads.persistence.entries import StoredEntry


@dataclass(frozen=True, slots=True, kw_only=True)
class TurnParties:
    causer: str
    """The user who caused the turn, whose use of the keys it counts as."""
    project_id: ProjectId
    """The Thread's project, whose rule says who may use the keys."""


class EntryReader(Protocol):
    async def find(self, thread_id: ThreadId, number: int) -> StoredEntry | None: ...


class ThreadPlaceReader(Protocol):
    async def host_and_project(self, thread_id: ThreadId) -> tuple[str, ProjectId]:
        """The Thread's host and its project."""
        ...


async def turn_parties(
    entries: EntryReader, threads: ThreadPlaceReader, thread_id: ThreadId, request_entry: int
) -> TurnParties:
    stored = await entries.find(thread_id, request_entry)
    request = stored.entry().payload if stored is not None else None
    if not isinstance(request, TurnRequestedPayload):
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's request entry is missing.")
    host, project_id = await threads.host_and_project(thread_id)
    causer = request.requested_by
    if causer is None and request.covers:
        answered = await entries.find(thread_id, max(request.covers))
        author = answered.entry().author if answered is not None else None
        if isinstance(author, UserAuthor):
            causer = author.user_id
    return TurnParties(causer=causer or host, project_id=project_id)
