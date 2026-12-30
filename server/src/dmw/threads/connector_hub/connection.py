"""One authenticated connector connection: its socket, identity and per-connection state.

Frames are sent one at a time (a lock), because the receive loop and other tasks (the
runner dispatching, a revocation) send on the same socket. A send on a broken socket is
not an error for the sender: the connection is closing, and reliable messages are sent
again after the reconnect (connector-protocol.md, Delivery).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.kernel.structured_logging import log_fields
from dmw.threads.connector_hub.pc_requests import AnswerWaits
from dmw.threads.protocol.connector_messages import (
    AgentProgramChosenMessage,
    AgentSignInStartedMessage,
    AgentSignOutStartedMessage,
    DraftReadAnswerMessage,
    PageOpenedMessage,
    PcRequestAnswerMessage,
    ToolApprovalAnsweredMessage,
)

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import ConnectorId, UserId
    from dmw.threads.connector_hub.transport import CloseCode, ConnectorSocket
    from dmw.threads.protocol.agent_program_messages import AgentProgramChoice
    from dmw.threads.protocol.agent_sign_in_messages import AgentSignInStart
    from dmw.threads.protocol.agent_sign_out_messages import AgentSignOutStart
    from dmw.threads.protocol.draft_messages import DraftText, DraftUnavailable
    from dmw.threads.protocol.page_messages import PageOpening
    from dmw.threads.protocol.tool_approval_messages import ToolApprovalOutcome

_logger: Final = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SentCancel:
    """A `turn.cancel` frame: its answer names `message_id` (`in_reply_to`)."""

    message_id: str
    sent_at: datetime


@dataclass(slots=True)
class ConnectorConnection:
    socket: ConnectorSocket
    connection_id: str
    connector_id: ConnectorId
    user_id: UserId
    opened_at: datetime
    last_received_at: datetime
    features: frozenset[str]
    held_turns: frozenset[str] | None = None
    """The turns its `connector.hello` named, running or with a result to come; `None` before."""
    progress_sequences: dict[str, int] = field(default_factory=dict)
    """Turn ID → the newest progress sequence seen; older progress is dropped."""
    cancels_unacknowledged: dict[str, SentCancel] = field(default_factory=dict)
    """Turn ID → the `turn.cancel` last sent on this connection, until it is answered."""
    page_openings: AnswerWaits[PageOpening] = field(default_factory=AnswerWaits)
    """The web requests waiting for a `page.opened`."""
    draft_reads: AnswerWaits[DraftText | DraftUnavailable] = field(default_factory=AnswerWaits)
    """The agents' draft checks and submissions waiting for a `draft.read.answer` (T-3b)."""
    sign_in_starts: AnswerWaits[AgentSignInStart] = field(default_factory=AnswerWaits)
    """The web requests waiting for an `agent_sign_in.started`."""
    sign_out_starts: AnswerWaits[AgentSignOutStart] = field(default_factory=AnswerWaits)
    """The web requests waiting for an `agent_sign_out.started`."""
    program_choices: AnswerWaits[AgentProgramChoice] = field(default_factory=AnswerWaits)
    """The web requests waiting for an `agent_program.chosen`."""
    tool_approval_answers: AnswerWaits[ToolApprovalOutcome] = field(default_factory=AnswerWaits)
    """The web requests waiting for a `tool_approval.answered`."""
    closed: bool = False
    _send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def answered(self, message: PcRequestAnswerMessage) -> None:
        """Hand the connector's answer to the web request waiting for it (`pc_requests`)."""
        match message:
            case PageOpenedMessage():
                self.page_openings.answered(message.in_reply_to, message.payload.outcome)
            case DraftReadAnswerMessage():
                self.draft_reads.answered(message.in_reply_to, message.payload.outcome)
            case AgentSignInStartedMessage():
                self.sign_in_starts.answered(message.in_reply_to, message.payload.outcome)
            case AgentSignOutStartedMessage():
                self.sign_out_starts.answered(message.in_reply_to, message.payload.outcome)
            case AgentProgramChosenMessage():
                self.program_choices.answered(message.in_reply_to, message.payload.outcome)
            case ToolApprovalAnsweredMessage():
                self.tool_approval_answers.answered(message.in_reply_to, message.payload.outcome)

    async def send(self, text: str) -> bool:
        """Send one frame; False if the socket is gone."""
        if self.closed:
            return False
        async with self._send_lock:
            try:
                await self.socket.send(text)
            except Exception:  # noqa: BLE001 - any failure means the socket is gone
                _logger.info(
                    "A connector socket broke while sending",
                    extra=log_fields(connector_id=str(self.connector_id)),
                )
                self.closed = True
                return False
        return True

    async def close(self, code: CloseCode) -> None:
        if self.closed:
            return
        self.closed = True
        async with self._send_lock:
            try:
                await self.socket.close(code)
            except Exception:  # noqa: BLE001 - closing a broken socket has nothing to report
                _logger.debug("A connector socket was already gone when closed")
