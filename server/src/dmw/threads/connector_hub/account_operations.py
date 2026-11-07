"""The agent account operations the server follows (`agent_account/1`; connector-protocol.md).

The person asks in the web app to sign an agent on one of their PCs in or out. The server sends
that PC's current connection one `agent_account.start`, waits for its answer (`pc_requests`),
and then follows the connector's reports until the operation ends, so the web app sees the
state with the PC list it already refreshes. Nothing is stored: a restart forgets them, and
nothing is ever sent again.

One writer: only `AccountOperations` changes an operation, and only

- by the request: it opens the operation, and ends it `no_answer` when no answer came in time;
- by a report from the operation's own connection while that is the connector's current one,
  sent as the operation's user and naming its operation ID; an answer counts once, as the answer
  to its start, while the operation is `requested`. The hub's message handlers hand both over in
  the order the connection's frames came (`handlers`);
- once its connection is no longer the connector's current one, or `FOLLOW` after the request,
  still live: `no_answer`.

An end never changes. The server keeps no order of the live states: the connector owns the
transitions. Everything else is dropped quietly, as answers nobody waits for are.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING, Final, Literal, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import generate_uuid7
from dmw.kernel.structured_logging import log_fields
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.pc_requests import PcRequestUnanswered
from dmw.threads.protocol.agent_account_messages import (
    AGENT_ACCOUNT_FEATURE,
    AgentAccountAction,
    AgentAccountFailure,
    AgentAccountRefusal,
    AgentAccountStart,
    AgentAccountState,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.ids import ConnectorId, UserId
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.protocol.agent_account_messages import (
        AgentAccountChanged,
        AgentAccountStarted,
    )
    from dmw.threads.protocol.turns import AgentSetupKind

_logger: Final = logging.getLogger(__name__)

FOLLOW: Final = timedelta(minutes=15)
"""How long a live operation is followed after its request: past the connector's own ten
minutes and the half minute its end may take to arrive."""
KEPT_AFTER_END: Final = timedelta(minutes=10)
"""How long an ended operation stays listed, and its key remembered."""
MAXIMUM_PER_CONNECTOR: Final = 8

REQUESTED: Final = "requested"
"""Sent to the PC; its answer is not in yet."""

type AccountOperationState = (
    Literal["requested"] | AgentAccountState | AgentAccountRefusal | PcRequestUnanswered
)
"""Where an operation is, as the server knows it: the connector's state or refusal, or
`update_needed` (never sent) and `no_answer` (no answer, or no end, came)."""

_LIVE: Final[frozenset[AccountOperationState]] = frozenset(
    {
        REQUESTED,
        AgentAccountState.STARTING,
        AgentAccountState.AWAITING_PERSON,
        AgentAccountState.CHECKING,
    }
)


@dataclass(frozen=True, slots=True)
class AccountRequest:
    """What the person asked, and the key a retry of that same request repeats."""

    client_request_id: str
    agent_id: str
    setup: AgentSetupKind
    action: AgentAccountAction


@dataclass(frozen=True, slots=True)
class AccountOperation:
    operation_id: str
    request: AccountRequest
    user_id: UserId
    connection_id: str
    """The connection its start went to, and the only one that may report on it; empty for an
    answer the server gave without sending."""
    start_message_id: str
    state: AccountOperationState
    failure: AgentAccountFailure | None
    """Why it `failed`; `None` in every other state."""
    requested_at: datetime
    ended_at: datetime | None

    @property
    def ended(self) -> bool:
        return self.state not in _LIVE


def reported(
    operation: AccountOperation,
    state: AccountOperationState,
    failure: AgentAccountFailure | None,
    now: datetime,
) -> AccountOperation | None:
    """`operation` in the state reported for it, or `None` once it has ended: an end never
    changes."""
    if operation.ended:
        return None
    ends = state not in _LIVE
    return replace(operation, state=state, failure=failure, ended_at=now if ends else None)


@final
class AccountOperations:
    """Per connector, its followed operations by operation ID, oldest first."""

    __slots__ = ("_current_connection", "_now", "_operations")

    def __init__(
        self,
        *,
        now: Callable[[], datetime],
        current_connection: Callable[[ConnectorId], ConnectorConnection | None],
    ) -> None:
        self._now = now
        self._current_connection = current_connection
        self._operations: dict[ConnectorId, dict[str, AccountOperation]] = {}

    async def request(
        self, connector_id: ConnectorId, user_id: UserId, request: AccountRequest
    ) -> AccountOperation:
        """Ask the connector once, for `user_id`, and wait for its answer, which the message
        handlers apply as it comes; then the operation as it stands. A retry of the same request
        returns its operation and sends nothing, also while the PC is offline; an older connector
        is sent nothing (`update_needed`). Raises `idempotency_key_conflict` when the request's
        key names another request, and `connector_offline` for a new one while the PC is not
        connected."""
        known = self.known(connector_id, user_id, request)
        if known is not None:
            return known
        connection = self._current_connection(connector_id)
        if connection is None:
            raise DmwError(ErrorCode.CONNECTOR_OFFLINE, "The connector is not connected now.")
        operation_id = str(generate_uuid7())
        if AGENT_ACCOUNT_FEATURE not in connection.features:
            return self._unsent(user_id, request, operation_id, PcRequestUnanswered.UPDATE_NEEDED)
        start = AgentAccountStart(
            operation_id=operation_id,
            agent_id=request.agent_id,
            setup=request.setup,
            action=request.action,
        )
        frame, message_id = outbound.agent_account_start(self._now(), start)
        opened = self.open(
            connection, user_id, request, operation_id=operation_id, start_message_id=message_id
        )
        if opened.ended:
            return opened
        _logger.info(
            "An agent account operation was asked",
            extra=log_fields(
                connector_id=str(connector_id),
                operation_id=operation_id,
                agent_id=request.agent_id,
                setup=request.setup.value,
                action=request.action.value,
            ),
        )
        answer = await connection.account_starts.ask(
            connection, feature=AGENT_ACCOUNT_FEATURE, frame=frame, message_id=message_id
        )
        if isinstance(answer, PcRequestUnanswered):
            self.unanswered(connector_id, operation_id)
        followed = self.current(connector_id, operation_id)
        if followed is not None:
            return followed
        # Ended and forgotten at the bound while this request woke: its answer is all there is.
        if isinstance(answer, PcRequestUnanswered):
            return reported(opened, PcRequestUnanswered.NO_ANSWER, None, self._now()) or opened
        return reported(opened, answer.outcome, answer.failure, self._now()) or opened

    def known(
        self, connector_id: ConnectorId, user_id: UserId, request: AccountRequest
    ) -> AccountOperation | None:
        """The operation a retry of `request` repeats; `idempotency_key_conflict` when its key
        names another request."""
        key = (user_id, request.client_request_id)
        for operation in self._settled(connector_id).values():
            if (operation.user_id, operation.request.client_request_id) != key:
                continue
            if operation.request != request:
                raise DmwError(
                    ErrorCode.IDEMPOTENCY_KEY_CONFLICT,
                    "This request key was used for another account request on this PC.",
                )
            return operation
        return None

    def open(
        self,
        connection: ConnectorConnection,
        user_id: UserId,
        request: AccountRequest,
        *,
        operation_id: str,
        start_message_id: str,
    ) -> AccountOperation:
        """Follow `user_id`'s new operation about to be sent on `connection`. At the bound the
        oldest ended one is forgotten; with only live ones there, the answer is `busy`, unsent."""
        operations = self._settled(connection.connector_id)
        if len(operations) >= MAXIMUM_PER_CONNECTOR:
            oldest_ended = next((key for key, kept in operations.items() if kept.ended), None)
            if oldest_ended is None:
                return self._unsent(user_id, request, operation_id, AgentAccountRefusal.BUSY)
            del operations[oldest_ended]
        operation = AccountOperation(
            operation_id=operation_id,
            request=request,
            user_id=user_id,
            connection_id=connection.connection_id,
            start_message_id=start_message_id,
            state=REQUESTED,
            failure=None,
            requested_at=self._now(),
            ended_at=None,
        )
        operations[operation_id] = operation
        self._operations[connection.connector_id] = operations
        return operation

    def answered(
        self, connection: ConnectorConnection, in_reply_to: str | None, answer: AgentAccountStarted
    ) -> bool:
        """The connector's answer to a start: its operation's state now, or a refusal. Whether it
        counted; only an answer that counted wakes the request waiting for it."""
        operation = self._bound(connection, answer.operation_id)
        if (
            operation is None
            or operation.state != REQUESTED
            or operation.start_message_id != in_reply_to
        ):
            return False
        self._move(connection.connector_id, operation, answer.outcome, answer.failure)
        return True

    def changed(self, connection: ConnectorConnection, report: AgentAccountChanged) -> None:
        operation = self._bound(connection, report.operation_id)
        if operation is not None:
            self._move(connection.connector_id, operation, report.state, report.failure)

    def unanswered(self, connector_id: ConnectorId, operation_id: str) -> None:
        """No answer came while the web request waited: it ends, and a late one is dropped."""
        operation = self._settled(connector_id).get(operation_id)
        if operation is not None and operation.state == REQUESTED:
            self._move(connector_id, operation, PcRequestUnanswered.NO_ANSWER, None)

    def current(self, connector_id: ConnectorId, operation_id: str) -> AccountOperation | None:
        return self._settled(connector_id).get(operation_id)

    def of_connector(
        self, connector_id: ConnectorId, user_id: UserId
    ) -> tuple[AccountOperation, ...]:
        """`user_id`'s operations on that PC, newest first."""
        followed = self._settled(connector_id).values()
        return tuple(operation for operation in reversed(followed) if operation.user_id == user_id)

    def _unsent(
        self,
        user_id: UserId,
        request: AccountRequest,
        operation_id: str,
        state: AccountOperationState,
    ) -> AccountOperation:
        """The server's own answer to a request it does not send; nothing is kept."""
        now = self._now()
        return AccountOperation(
            operation_id=operation_id,
            request=request,
            user_id=user_id,
            connection_id="",
            start_message_id="",
            state=state,
            failure=None,
            requested_at=now,
            ended_at=now,
        )

    def _bound(self, connection: ConnectorConnection, operation_id: str) -> AccountOperation | None:
        """The operation a report on `connection` may change: started on it, by its user, while
        it is the connector's current connection."""
        if connection.closed or self._current_connection(connection.connector_id) is not connection:
            return None
        operation = self._settled(connection.connector_id).get(operation_id)
        if operation is None or (operation.connection_id, operation.user_id) != (
            connection.connection_id,
            connection.user_id,
        ):
            return None
        return operation

    def _move(
        self,
        connector_id: ConnectorId,
        operation: AccountOperation,
        state: AccountOperationState,
        failure: AgentAccountFailure | None,
    ) -> None:
        moved = reported(operation, state, failure, self._now())
        if moved is not None:
            self._operations[connector_id][operation.operation_id] = moved

    def _settled(self, connector_id: ConnectorId) -> dict[str, AccountOperation]:
        """The connector's operations now. A live one whose connection is no longer the
        connector's current one, or past `FOLLOW`, ends `no_answer`; an end older than
        `KEPT_AFTER_END` is forgotten."""
        now = self._now()
        current = self._current_connection(connector_id)
        current_id = current.connection_id if current is not None else None
        settled: dict[str, AccountOperation] = {}
        for operation_id, operation in self._operations.get(connector_id, {}).items():
            kept = operation
            if not kept.ended and kept.connection_id != current_id:
                kept = replace(kept, state=PcRequestUnanswered.NO_ANSWER, ended_at=now)
            elif not kept.ended and now - kept.requested_at >= FOLLOW:
                kept = replace(
                    kept, state=PcRequestUnanswered.NO_ANSWER, ended_at=kept.requested_at + FOLLOW
                )
            if kept.ended_at is not None and now - kept.ended_at >= KEPT_AFTER_END:
                continue
            settled[operation_id] = kept
        if settled:
            self._operations[connector_id] = settled
        else:
            self._operations.pop(connector_id, None)
        return settled
