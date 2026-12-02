"""Messages from a connector to the server (connector-protocol.md, Connector to server).

Keychain messages (`keychain.get`, `keychain.put`) join in M4 behind the `keychain`
feature.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Final, Literal

from pydantic import Field

from dmw.threads.protocol.agent_program_messages import AgentProgramAnswer
from dmw.threads.protocol.agent_sign_in_messages import AgentSignInAnswer
from dmw.threads.protocol.agent_sign_out_messages import AgentSignOutAnswer
from dmw.threads.protocol.capabilities import CapabilityReport
from dmw.threads.protocol.draft_messages import DraftReadAnswer
from dmw.threads.protocol.envelope import ErrorMessage, ProtocolMessage
from dmw.threads.protocol.page_messages import PageOpened
from dmw.threads.protocol.progress import ProgressEvent
from dmw.threads.protocol.tool_approval_messages import PendingToolApproval, ToolApprovalAnswered
from dmw.threads.protocol.turn_payloads import TurnFinishedPayload
from dmw.threads.protocol.turns import TurnAttempt
from dmw.threads.protocol.values import (
    Base64UrlValue,
    FeatureName,
    Problem,
    ProtocolModel,
    ProtocolVersion,
    ShortText,
    UuidV7,
)


class RunningTurnState(StrEnum):
    """A turn the connector holds and has not delivered (connector.md, States)."""

    ACCEPTED = "accepted"
    RUNNING = "running"
    CANCELLING = "cancelling"
    FINISHING = "finishing"


class ReportedTurnState(StrEnum):
    """The connector's answer to a repeated `turn.start`."""

    ACCEPTED = "accepted"
    RUNNING = "running"
    CANCELLING = "cancelling"
    FINISHING = "finishing"
    DELIVERED = "delivered"
    UNKNOWN = "unknown"


class CancelAcknowledgement(StrEnum):
    CANCELLING = "cancelling"
    ALREADY_FINISHED = "already_finished"
    UNKNOWN = "unknown"


AGENT_SESSION_EVICTION_FEATURE: Final = "agent_session_eviction/1"
"""The connector may close an idle agent session to give its agent process slot to a new
session, and reports it as `evicted` (connector.md CN-14; X-2, built provisionally, awaiting
acceptance). A connector evicts only where the server agreed to it."""


class AgentSessionClosedReason(StrEnum):
    CLOSED_BY_SERVER = "closed_by_server"
    AGENT_EXITED = "agent_exited"
    CONNECTOR_RESTARTED = "connector_restarted"
    EVICTED = "evicted"
    """Idle, it gave its agent process slot to another session, the least recently used
    first (`agent_session_eviction/1`). Its Thread's next turn starts a new session with its
    preamble (threads.md T-5)."""


class AuthResponse(ProtocolModel):
    connector_id: UuidV7
    signature: Base64UrlValue
    """Ed25519 over `dmw-connector-auth/1\\n<server origin>\\n<connector id>\\n<nonce>`."""
    connector_version: ShortText
    protocol_versions: Annotated[list[ProtocolVersion], Field(min_length=1)]
    features: list[FeatureName]


class RunningTurn(ProtocolModel):
    turn_id: UuidV7
    state: RunningTurnState


class ConnectorHello(ProtocolModel):
    report: CapabilityReport
    running_turns: list[RunningTurn]
    live_agent_sessions: list[UuidV7]
    pending_result_turn_ids: list[UuidV7]


class CapabilitiesChanged(ProtocolModel):
    report: CapabilityReport


class TurnAccepted(ProtocolModel):
    turn_id: UuidV7
    attempt: TurnAttempt


class TurnRejected(ProtocolModel):
    """Nothing was contacted. `retriable`: the same turn may be sent again unchanged, as
    the next attempt."""

    turn_id: UuidV7
    attempt: TurnAttempt
    retriable: bool
    problem: Problem
    pending_approval: PendingToolApproval | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """With `tool_consent_required`, from a connector that speaks `tool_approvals/1`: the
    request the turn waits on, for the Thread to show (connector.md TA-6)."""


class TurnStatus(ProtocolModel):
    turn_id: UuidV7
    state: ReportedTurnState


class TurnProgress(ProtocolModel):
    turn_id: UuidV7
    progress_sequence: Annotated[int, Field(ge=1)]
    """Increases per turn; the hub drops anything not newer than what it has."""
    events: list[ProgressEvent]


class TurnCancelAck(ProtocolModel):
    turn_id: UuidV7
    state: CancelAcknowledgement


class AgentSessionClosed(ProtocolModel):
    session_key: UuidV7
    reason: AgentSessionClosedReason


class Heartbeat(ProtocolModel):
    running_turn_ids: list[UuidV7]
    free_turn_slots: Annotated[int, Field(ge=0)] | None
    """Agent slots free now (connector.md CN-14); `null` where the PC owner set no limit."""


class AuthResponseMessage(ProtocolMessage):
    type: Literal["auth.response"]
    payload: AuthResponse


class ConnectorHelloMessage(ProtocolMessage):
    """Reliable: re-sent until `connector.hello.ack`."""

    type: Literal["connector.hello"]
    payload: ConnectorHello


class CapabilitiesChangedMessage(ProtocolMessage):
    type: Literal["capabilities.changed"]
    payload: CapabilitiesChanged


class TurnAcceptedMessage(ProtocolMessage):
    type: Literal["turn.accepted"]
    payload: TurnAccepted


class TurnRejectedMessage(ProtocolMessage):
    type: Literal["turn.rejected"]
    payload: TurnRejected


class TurnStatusMessage(ProtocolMessage):
    type: Literal["turn.status"]
    payload: TurnStatus


class TurnProgressMessage(ProtocolMessage):
    """Lossy: never repeated."""

    type: Literal["turn.progress"]
    payload: TurnProgress


class TurnFinishedMessage(ProtocolMessage):
    """Reliable: re-sent until `turn.finished.ack`; idempotent by `turn_id`."""

    type: Literal["turn.finished"]
    payload: TurnFinishedPayload


class TurnCancelAckMessage(ProtocolMessage):
    type: Literal["turn.cancel.ack"]
    payload: TurnCancelAck


class AgentSessionClosedMessage(ProtocolMessage):
    type: Literal["agent_session.closed"]
    payload: AgentSessionClosed


class PageOpenedMessage(ProtocolMessage):
    """Feature `pages/1`: the answer to `page.open`, `in_reply_to` its message ID."""

    type: Literal["page.opened"]
    payload: PageOpened


class DraftReadAnswerMessage(ProtocolMessage):
    """Feature `run_boxes/1`: the answer to `draft.read`, `in_reply_to` its message ID."""

    type: Literal["draft.read.answer"]
    payload: DraftReadAnswer


class AgentSignInStartedMessage(ProtocolMessage):
    """Feature `agent_sign_in/1`: the answer to `agent_sign_in.start`, `in_reply_to` its
    message ID."""

    type: Literal["agent_sign_in.started"]
    payload: AgentSignInAnswer


class AgentSignOutStartedMessage(ProtocolMessage):
    """Feature `agent_sign_out/1`: the answer to `agent_sign_out.start`, `in_reply_to` its
    message ID."""

    type: Literal["agent_sign_out.started"]
    payload: AgentSignOutAnswer


class AgentProgramChosenMessage(ProtocolMessage):
    """Feature `agent_programs/1`: the answer to `agent_program.use_tested`, `in_reply_to` its
    message ID."""

    type: Literal["agent_program.chosen"]
    payload: AgentProgramAnswer


class ToolApprovalAnsweredMessage(ProtocolMessage):
    """Feature `tool_approvals/1`: the answer to `tool_approval.answer`, `in_reply_to` its
    message ID."""

    type: Literal["tool_approval.answered"]
    payload: ToolApprovalAnswered


class HeartbeatMessage(ProtocolMessage):
    """Lossy: never repeated."""

    type: Literal["heartbeat"]
    payload: Heartbeat


PcRequestAnswerMessage = (
    PageOpenedMessage
    | DraftReadAnswerMessage
    | AgentSignInStartedMessage
    | AgentSignOutStartedMessage
    | AgentProgramChosenMessage
    | ToolApprovalAnsweredMessage
)
"""A connector's answer to a person's request of their PC, which a web request waits on
(`pc_requests`); `in_reply_to` names the request. A union at run time too, so the hub tells
these answers apart from every other message by this one list."""


ConnectorToServerMessage = Annotated[
    AuthResponseMessage
    | ConnectorHelloMessage
    | CapabilitiesChangedMessage
    | TurnAcceptedMessage
    | TurnRejectedMessage
    | TurnStatusMessage
    | TurnProgressMessage
    | TurnFinishedMessage
    | TurnCancelAckMessage
    | AgentSessionClosedMessage
    | PageOpenedMessage
    | DraftReadAnswerMessage
    | AgentSignInStartedMessage
    | AgentSignOutStartedMessage
    | AgentProgramChosenMessage
    | ToolApprovalAnsweredMessage
    | HeartbeatMessage
    | ErrorMessage,
    Field(discriminator="type"),
]
