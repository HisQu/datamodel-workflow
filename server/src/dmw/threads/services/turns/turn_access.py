"""A connector turn runs for its host (Q-42) only while they may read its project. Every send
of it, a first one, a retry's or a reconnect's, and every read of its frozen source inputs
asks module A again (`ProjectReaders`). Once A refuses, the turn ends failed with
`permission_denied`, reason `project_access_ended`, and its Thread shows why; nothing more
goes to the connector, and the turn's source-read token is revoked with its result."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.events import publish_state_changed
from dmw.threads.protocol.turns import ProviderContact

if TYPE_CHECKING:
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import TurnId
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import ProjectReaders
    from dmw.threads.services.turns.turn_results import TurnResults


@final
class TurnAccess:
    __slots__ = ("_events", "_readers", "_results", "_storage")

    def __init__(
        self,
        readers: ProjectReaders,
        storage: ThreadsStorage,
        results: TurnResults,
        events: EventBus,
    ) -> None:
        self._readers = readers
        self._storage = storage
        self._results = results
        self._events = events

    async def ended(self, turn_id: TurnId, *, sent_before: bool) -> bool:
        """Whether the turn's host may no longer read its project; if so, it has ended. A
        turn sent before may already run at its connector: whether it reached a provider is
        then unknown (`possible`)."""
        turn = await self._storage.turns.find(turn_id)
        if turn is None or await self._readers.may_read(turn.project_id, turn.host):
            return False
        error = DmwError(
            ErrorCode.PERMISSION_DENIED,
            "The turn's host may no longer read this project, so the turn ended.",
            details={"reason": "project_access_ended"},
        )
        contact = ProviderContact.POSSIBLE if sent_before else ProviderContact.NONE
        await self._results.fail(turn, error, provider_contact=contact)
        await publish_state_changed(self._events, self._storage.threads, turn.thread_id)
        return True
