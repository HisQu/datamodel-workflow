"""Sending turns to the host's connector (threads.md T-11; connector-protocol.md).

A queued turn of a live Thread is dispatched when its attached connector is online: the
record moves to `dispatched` first, then `turn.start` goes out. A `fresh` or `isolated`
session gets its agent session record and a new MCP token scoped to it; a `continue`
turn gets none. Re-sending keeps the turn ID and attempt; `attempt` grows only after a
retriable rejection.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.protocol.turns import AgentSessionMode, McpAccess, TurnStart
from dmw.threads.connector_hub.protocol.values import format_timestamp
from dmw.threads.domain.lifecycles import AgentSessionState, ThreadState, TurnEvent, TurnState
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.events import ThreadStateChanged
from dmw.threads.persistence.hosting import StoredAgentSession

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ThreadId, TurnId
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.ports import SessionTokens


@final
class TurnSender:
    __slots__ = ("_events", "_hub", "_not_before", "_now", "_storage", "_tokens")

    def __init__(
        self,
        hub: ConnectorHub,
        storage: ThreadsStorage,
        tokens: SessionTokens,
        events: EventBus,
        *,
        now: Callable[[], datetime],
    ) -> None:
        self._hub = hub
        self._storage = storage
        self._tokens = tokens
        self._events = events
        self._now = now
        self._not_before: dict[TurnId, datetime] = {}

    def hold_back(self, turn_id: TurnId, until: datetime) -> None:
        """Do not send this turn again before `until` (the connector was busy)."""
        self._not_before[turn_id] = until

    async def dispatch_thread(self, thread_id: ThreadId) -> None:
        thread = await self._storage.threads.find(thread_id)
        if thread is None or thread.state is not ThreadState.LIVE:
            return
        if thread.attached_connector is None:
            return
        connection = self._hub.connection(thread.attached_connector)
        if connection is None:
            return
        for turn in await self._storage.turns.list_of_thread(thread_id, [TurnState.QUEUED]):
            not_before = self._not_before.get(turn.turn_id)
            if not_before is not None and self._now() < not_before:
                continue
            self._not_before.pop(turn.turn_id, None)
            await self.send(connection, turn, first=True)

    async def send(self, connection: ConnectorConnection, turn: TurnRecord, *, first: bool) -> None:
        """Send `turn.start`: the first time after moving the record to `dispatched`;
        again with the same attempt for a turn already dispatched to this connector."""
        now = self._now()
        request = await self._request(turn)
        if first:
            moved = await self._storage.turns.transition(
                turn,
                TurnEvent.DISPATCH,
                now=now,
                changes={"connector_id": connection.connector_id.value, "dispatched_at": now},
            )
            if moved is None:
                return
            turn = moved
        else:
            await self._storage.turns.update_details(turn.turn_id, {"dispatched_at": now}, now)
        mcp = await self._session_access(connection, turn, request)
        start = TurnStart(
            turn_id=str(turn.turn_id),
            attempt=turn.attempt,
            thread_id=str(turn.thread_id),
            project_id=str(turn.project_id),
            request_entry_number=turn.request_entry,
            based_on_entry_number=request.based_on_entry,
            kind=request.turn_kind,
            step_key=request.step_key,
            route=request.route,
            permission_profile=request.permission_profile,
            agent_session=request.session,
            input=list(request.input),
            input_digest=request.input_digest,
            tools=request.tools,
            limits=request.limits,
            mcp=mcp,
        )
        await connection.send(outbound.turn_start(now, start))
        await self._events.publish(ThreadStateChanged(thread_id=turn.thread_id))

    async def _session_access(
        self, connection: ConnectorConnection, turn: TurnRecord, request: TurnRequestedPayload
    ) -> McpAccess | None:
        if request.session.mode is AgentSessionMode.CONTINUE:
            return None
        key = AgentSessionKey.parse(request.session.key)
        issued = await self._tokens.issue(
            host=turn.host,
            project_id=turn.project_id,
            thread_id=turn.thread_id,
            session_key=key,
            connector_id=connection.connector_id,
        )
        existing = await self._storage.sessions.find(key)
        if existing is None:
            await self._storage.sessions.insert(
                StoredAgentSession(
                    session_key=key.value,
                    thread_id=turn.thread_id.value,
                    project_id=turn.project_id.value,
                    connector_id=connection.connector_id.value,
                    route=request.route.model_dump(mode="json"),
                    permission_profile=request.permission_profile,
                    skill_servers=tuple(request.tools.skill_servers),
                    isolated=request.session.mode is AgentSessionMode.ISOLATED,
                    state=AgentSessionState.ACTIVE,
                    opened_at=self._now(),
                    token_expires_at=issued.expires_at,
                    closed_at=None,
                    close_reason=None,
                    close_delivered=False,
                )
            )
        else:
            await self._storage.sessions.extend_token(key, issued.expires_at)
        return McpAccess(
            url=self._hub.policy.mcp_endpoint_url,
            token=issued.token,
            expires_at=format_timestamp(issued.expires_at),
        )

    async def _request(self, turn: TurnRecord) -> TurnRequestedPayload:
        stored = await self._storage.entries.find(turn.thread_id, turn.request_entry)
        payload = stored.entry().payload if stored is not None else None
        if not isinstance(payload, TurnRequestedPayload) or payload.turn_id != str(turn.turn_id):
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's request entry is missing.")
        return payload
