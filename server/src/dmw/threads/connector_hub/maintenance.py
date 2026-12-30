"""What the hub does by the clock (threads.md T-8, T-11; connector-protocol.md).

One sweep, run every few seconds by the module, and directly by tests with their clock:

1. A live Thread whose connector has been offline for `host_offline_grace_seconds` is
   saved; that connector's agent sessions close and their tokens are revoked.
2. A turn sent to a connector that has been offline for `turn_orphan_timeout_seconds`
   failed with `connector_lost` and `provider_contact: possible`; never repeated.
3. A result kept on a turn's record whose delivery a failed write cut off is delivered.
4. A `turn.start` without an answer after `turn_dispatch_timeout_seconds` is offered again,
   once its connector's hello came without naming the turn, or none came in that time,
   and an unanswered `turn.cancel` sent again.
5. Queued turns of live Threads go out once their connector is online.

A failure in one Run's part is logged with the Run's ID, and the sweep goes on with the others.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.background_tasks import ended_or_logged
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads.domain.entries import HostingReason
from dmw.threads.domain.lifecycles import ThreadState, TurnState
from dmw.threads.domain.turn_control import ServerEnd
from dmw.threads.protocol.server_messages import AgentSessionCloseReason

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime

    from dmw.kernel.ids import ConnectorId, ThreadId
    from dmw.threads.connector_hub.dispatch import TurnSender
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.turns.presence import ConnectorPresence
    from dmw.threads.services.turns.runner import Runner
    from dmw.threads.services.turns.turn_results import TurnResults

_logger: Final = logging.getLogger(__name__)
_SENT_STATES: Final = (TurnState.DISPATCHED, TurnState.RUNNING, TurnState.CANCELLING)


@dataclass(frozen=True, slots=True, kw_only=True)
class MaintenanceParts:
    hub: ConnectorHub
    sender: TurnSender
    storage: ThreadsStorage
    presence: ConnectorPresence
    hosting: Hosting
    results: TurnResults
    runner: Runner
    now: Callable[[], datetime]


@final
class HubMaintenance:
    __slots__ = ("_parts",)

    def __init__(self, parts: MaintenanceParts) -> None:
        self._parts = parts

    async def sweep(self) -> None:
        await self._save_threads_after_grace()
        await self._fail_orphans()
        for thread_id in await self._parts.results.recover(kept_only=True):
            await self._guarded(thread_id, self._parts.runner.advance(thread_id))
        await self._send_again()
        await self._dispatch_queued()

    async def _guarded(self, thread_id: ThreadId, work: Awaitable[None]) -> None:
        await ended_or_logged(work, _logger, "A Run's part of the sweep", thread_id=str(thread_id))

    async def _save_threads_after_grace(self) -> None:
        parts = self._parts
        policy = parts.hub.policy
        now = parts.now()
        for thread in await parts.storage.threads.list_in_state(ThreadState.LIVE):
            connector_id = thread.attached_connector
            if connector_id is None or parts.presence.is_online(connector_id):
                continue
            if now - parts.presence.offline_since(connector_id) < policy.host_offline_grace:
                continue
            await self._guarded(thread.thread_id, self._save(thread.thread_id, connector_id))

    async def _save(self, thread_id: ThreadId, connector_id: ConnectorId) -> None:
        await self._parts.hosting.save_after_offline(
            thread_id, HostingReason.CONNECTOR_OFFLINE, connector_id=connector_id
        )
        # Only the offline PC's: the host may have moved the Thread on meanwhile (Sol R3 S5).
        await self._parts.hub.close_thread_sessions(
            thread_id, AgentSessionCloseReason.THREAD_SAVED, on=connector_id
        )

    async def _fail_orphans(self) -> None:
        parts = self._parts
        now = parts.now()
        for turn in await parts.storage.turns.list_in_states(_SENT_STATES):
            connector_id = turn.connector_id
            if connector_id is None or parts.presence.is_online(connector_id):
                continue
            if (
                now - parts.presence.offline_since(connector_id)
                < parts.hub.policy.turn_orphan_timeout
            ):
                continue
            await self._guarded(turn.thread_id, self._end_orphan(turn))

    async def _end_orphan(self, turn: TurnRecord) -> None:
        lost = DmwError(
            ErrorCode.CONNECTOR_LOST, "The host's connector did not return during the turn."
        )
        end = ServerEnd(sent_only=True)
        if await self._parts.results.fail(turn, lost, end=end) is not None:
            await self._parts.runner.advance(turn.thread_id)

    async def _send_again(self) -> None:
        parts = self._parts
        now = parts.now()
        timeout = parts.hub.policy.dispatch_timeout
        for turn in await parts.storage.turns.list_in_states([TurnState.DISPATCHED]):
            connection = (
                parts.hub.connection(turn.connector_id) if turn.connector_id is not None else None
            )
            if connection is None or turn.dispatched_at is None:
                continue
            # Its hello names the turns the PC holds; without one in time it is taken to hold none.
            awaited = connection.held_turns is None and now - connection.opened_at < timeout
            if awaited or str(turn.turn_id) in (connection.held_turns or ()):
                continue
            if now - turn.dispatched_at >= timeout:
                await parts.sender.offer(connection, turn)
        for connection in parts.hub.connections():
            for turn_text, sent in list(connection.cancels_unacknowledged.items()):
                if now - sent.sent_at >= timeout:
                    await parts.hub.send_cancel(connection.connector_id, TurnId.parse(turn_text))

    async def _dispatch_queued(self) -> None:
        parts = self._parts
        for turn in await parts.storage.turns.list_in_states([TurnState.QUEUED]):
            await parts.sender.dispatch_thread(turn.thread_id)
