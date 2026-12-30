"""Sending turns to the host's connector (threads.md T-11; connector-protocol.md).

A queued turn of a live Thread is dispatched when its attached connector is online: the
turn's record grants each `turn.start` first (`Offer`, moving it to `dispatched` the first
time), then the frame goes out, named by the message ID the record keeps. A `fresh`,
`isolated` or `resume` session gets its agent session record and a new MCP token scoped to
it; a `continue` turn gets none. Re-sending keeps the turn ID and attempt; `attempt` grows
only after a retriable rejection.

A tool run an agent turn called (`called_in`) goes to that turn's connector, not to the
Thread's current one, while that turn runs; once it has ended, the run fails unstarted.

A turn that can't be sent ends failed with its problem; after a failure that may pass, a
later sweep sends it again. Neither reaches the caller: one Run's turn holds up no other's.

A tool turn (processes.md P-6) goes out through `ToolTurnSender` (`tool_dispatch.py`), in
the turn's lane like any other. Built-in tool turns run on the server and are never sent.
"""

from __future__ import annotations

import logging
from functools import partial
from typing import TYPE_CHECKING, Final, final

from pydantic import ValidationError

from dmw.kernel.background_tasks import ended_or_logged
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, TurnId, generate_uuid7
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.input_features import unagreed_needs
from dmw.threads.connector_hub.tool_dispatch import ToolTurnSender
from dmw.threads.domain.lifecycles import AgentSessionState, ThreadState, TurnState
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_control import Offer, ServerEnd, Verdict
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.events import publish_state_changed
from dmw.threads.persistence.sessions_offers import StoredAgentSession
from dmw.threads.protocol.draft_messages import RUN_BOXES_FEATURE
from dmw.threads.protocol.turns import RUN_PERMISSION_MODES_FEATURE, McpAccess, TurnStart
from dmw.threads.protocol.values import format_timestamp

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ThreadId
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.connector_hub.tool_offers import ToolFiles
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.frozen_scopes.file_sets import FileSets
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import (
        ConnectorIdentity,
        ParticipantDirectory,
        SessionTokens,
        ToolUploadTokens,
    )
    from dmw.threads.services.tool_turns.tool_uploads import UploadLimits
    from dmw.threads.services.turns.turn_access import TurnAccess
    from dmw.threads.services.turns.turn_results import TurnResults


_logger: Final = logging.getLogger(__name__)
_CALLER_RUNNING: Final = frozenset({TurnState.DISPATCHED, TurnState.RUNNING})
"""States of an agent turn whose `run_tool` runs still start: on its connector, in its slot."""


@final
class TurnSender:
    __slots__ = (
        "_access",
        "_events",
        "_hub",
        "_not_before",
        "_now",
        "_storage",
        "_tokens",
        "_tools",
    )

    def __init__(  # noqa: PLR0913 - collaborators, then the rest by keyword
        self,
        hub: ConnectorHub,
        storage: ThreadsStorage,
        tokens: SessionTokens,
        events: EventBus,
        *,
        tool_files: ToolFiles,
        participants: ParticipantDirectory,
        connectors: ConnectorIdentity,
        file_sets: FileSets,
        upload_tokens: ToolUploadTokens,
        upload_url: str,
        upload_limits: UploadLimits,
        results: TurnResults,
        access: TurnAccess,
        now: Callable[[], datetime],
    ) -> None:
        self._access = access
        self._hub = hub
        self._storage = storage
        self._tokens = tokens
        self._events = events
        self._now = now
        self._tools = ToolTurnSender(
            storage,
            events,
            tool_files=tool_files,
            participants=participants,
            connectors=connectors,
            file_sets=file_sets,
            upload_tokens=upload_tokens,
            upload_url=upload_url,
            upload_limits=upload_limits,
            results=results,
            grant=self._grant,
            now=now,
        )
        self._not_before: dict[TurnId, datetime] = {}

    def hold_back(self, turn_id: TurnId, until: datetime) -> None:
        """Do not send this turn before `until`: the connector was busy, or it failed."""
        self._not_before[turn_id] = until

    async def dispatch_thread(self, thread_id: ThreadId) -> None:
        """Send a live Thread's queued turns: each to the connector the Thread is attached
        to, except a tool run an agent turn called, which goes to that turn's connector."""
        thread = await self._storage.threads.find(thread_id)
        if thread is None or thread.state is not ThreadState.LIVE:
            return
        # A deleted project's queued turns stay queued until a restore (F121).
        if await self._access.held(thread.project_id):
            return
        attached = (
            self._hub.connection(thread.attached_connector)
            if thread.attached_connector is not None
            else None
        )
        for turn in await self._storage.turns.list_of_thread(thread_id, [TurnState.QUEUED]):
            if not turn.runs_on_server:
                await self._sent_or_failed(turn, partial(self._send_queued, attached, turn))

    async def _send_queued(self, attached: ConnectorConnection | None, turn: TurnRecord) -> None:
        request = await self._request(turn)
        connection = attached
        if isinstance(request, ToolTurnRequestedPayload) and request.called_in is not None:
            connection = await self._caller_connection(turn, request.called_in)
        if connection is None:
            return
        self._not_before.pop(turn.turn_id, None)
        await self._send(connection, turn, request)

    async def _sent_or_failed(
        self, turn: TurnRecord, sending: Callable[[], Awaitable[None]]
    ) -> None:
        """One turn's send; its failure stays with its Run. A failure that may pass
        (`retry_helps`, or one DMW doesn't know, as the database's) is logged and left to a
        later sweep; any other ends the turn with its problem, unless its connector took it."""
        not_before = self._not_before.get(turn.turn_id)
        if not_before is not None and self._now() < not_before:
            return
        ids = {"thread_id": str(turn.thread_id), "turn_id": str(turn.turn_id)}
        if not await ended_or_logged(self._ended(turn, sending), _logger, "Sending a turn", **ids):
            self.hold_back(turn.turn_id, self._now() + self._hub.policy.busy_retry_after)

    async def _ended(self, turn: TurnRecord, sending: Callable[[], Awaitable[None]]) -> None:
        try:
            await sending()
        except (DmwError, ValidationError) as error:
            problem = _lasting_problem(error)
            if problem is None:
                raise
            sent_before = turn.state is TurnState.DISPATCHED
            end = ServerEnd(unanswered=True)
            await self._access.end(turn, problem, sent_before=sent_before, end=end)

    async def _caller_connection(
        self, turn: TurnRecord, called_in: str
    ) -> ConnectorConnection | None:
        """The connector of the agent turn that called the run, which runs it in that turn's
        slot, whatever the Thread is attached to now; `None` while it is offline. A run whose
        calling turn is no longer running in this Thread fails here, and goes nowhere else."""
        caller = await self._storage.turns.find(TurnId.parse(called_in))
        if (
            caller is not None
            and caller.thread_id == turn.thread_id
            and caller.project_id == turn.project_id
            and caller.state in _CALLER_RUNNING
            and caller.connector_id is not None
        ):
            return self._hub.connection(caller.connector_id)
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The agent turn that asked for this tool run is no longer running, so the "
            "run does not start.",
            details={"called_in": called_in},
        )

    async def offer(self, connection: ConnectorConnection, turn: TurnRecord) -> None:
        """Send `turn.start` if the turn's record grants it: the first time from `queued`, or
        again with the same attempt from `dispatched` to the same connector before it answered.
        The record decides, so a resend read before a cancel, an acceptance or a requeue
        sends nothing (T-11)."""

        async def sending() -> None:
            await self._send(connection, turn, await self._request(turn))

        await self._sent_or_failed(turn, sending)

    async def _send(
        self,
        connection: ConnectorConnection,
        turn: TurnRecord,
        request: TurnRequestedPayload | ToolTurnRequestedPayload,
    ) -> None:
        # In the turn's lane from the access check through the frame, so a cancel the record
        # decides meanwhile sends its frame after this one.
        async with self._hub.lane(turn.turn_id):
            await self._send_in_lane(connection, turn, request)

    async def _send_in_lane(
        self,
        connection: ConnectorConnection,
        turn: TurnRecord,
        request: TurnRequestedPayload | ToolTurnRequestedPayload,
    ) -> None:
        # Every send passes here, a retry and a reconnect's too (`TurnAccess`).
        sent_before = turn.state is TurnState.DISPATCHED
        if await self._access.refusal(turn.turn_id, sent_before=sent_before) is not None:
            return
        if isinstance(request, ToolTurnRequestedPayload):
            await self._tools.send(connection, turn, request)
            return
        unagreed = unagreed_needs(request, connection.features)
        if unagreed is not None:
            raise unagreed
        granted = await self._grant(connection, turn)
        if granted is None:
            return
        turn, start_message = granted
        now = self._now()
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
            agent_setup=request.agent_setup,
            permission_mode=(
                request.permission_mode
                if RUN_PERMISSION_MODES_FEATURE in connection.features
                else None
            ),
            draft=request.draft,
        )
        await connection.send(outbound.turn_start(now, start, start_message))
        await publish_state_changed(self._events, self._storage.threads, turn.thread_id)

    async def _grant(
        self, connection: ConnectorConnection, turn: TurnRecord
    ) -> tuple[TurnRecord, str] | None:
        """The record as it grants the `turn.start` frame, with that frame's message ID;
        `None` if it grants none."""
        start_message = str(generate_uuid7())
        offer = Offer(
            connection.connector_id,
            turn.attempt,
            resend=turn.state is TurnState.DISPATCHED,
            start_message=start_message,
        )
        decision = await self._storage.turns.apply(turn.turn_id, offer, now=self._now())
        if decision.verdict is not Verdict.APPLIED:
            return None
        return decision.record, start_message

    async def _session_access(
        self, connection: ConnectorConnection, turn: TurnRecord, request: TurnRequestedPayload
    ) -> McpAccess | None:
        if not request.session.mode.opens_session:
            return None
        key = AgentSessionKey.parse(request.session.key)
        issued = await self._tokens.issue(
            host=turn.host,
            project_id=turn.project_id,
            thread_id=turn.thread_id,
            session_key=key,
            connector_id=connection.connector_id,
            skills_as_files=RUN_BOXES_FEATURE in connection.features,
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
                    agent_setup=request.agent_setup,
                    isolated=request.session.mode.closes_after_turn,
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

    async def _request(self, turn: TurnRecord) -> TurnRequestedPayload | ToolTurnRequestedPayload:
        stored = await self._storage.entries.find(turn.thread_id, turn.request_entry)
        payload = stored.entry().payload if stored is not None else None
        if not isinstance(
            payload, TurnRequestedPayload | ToolTurnRequestedPayload
        ) or payload.turn_id != str(turn.turn_id):
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's request entry is missing.")
        return payload


def _lasting_problem(error: DmwError | ValidationError) -> DmwError | None:
    """Why the turn can't be sent, if sending it again can't help."""
    if isinstance(error, DmwError):
        return None if error.code.value.retry_helps else error
    message = "What this turn recorded does not fit what a connector takes."
    return DmwError(ErrorCode.THREAD_LOG_INVALID, message, cause=error)
