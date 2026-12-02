"""Messages from the server to a connector (connector-protocol.md, Server to connector).

Keychain messages (`keychain.snapshot`, `keychain.put.result`) join in M4 behind the
`keychain` feature; new types are sent only to peers that agreed to their feature. A
`turn.start` for a tool turn is sent only to peers that agreed to `tool_runs/1`.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field

from dmw.threads.protocol.agent_program_messages import AgentProgramRequest
from dmw.threads.protocol.agent_sign_in_messages import AgentSignInRequest
from dmw.threads.protocol.agent_sign_out_messages import AgentSignOutRequest
from dmw.threads.protocol.draft_messages import DraftRead
from dmw.threads.protocol.envelope import ErrorMessage, ProtocolMessage
from dmw.threads.protocol.page_messages import PageOpen
from dmw.threads.protocol.tool_approval_messages import ToolApprovalAnswer
from dmw.threads.protocol.turn_payloads import TurnStartPayload
from dmw.threads.protocol.values import (
    Base64UrlValue,
    EmptyPayload,
    FeatureName,
    LocalName,
    Problem,
    ProtocolModel,
    ProtocolVersion,
    ServerOrigin,
    Timestamp,
    UuidV7,
)
from dmw.threads.protocol.workspace_messages import (
    WorkspaceChanged,
    WorkspaceSourceMoved,
)


class ClosingReason(StrEnum):
    SERVER_SHUTDOWN = "server_shutdown"
    REPLACED = "replaced"
    """Another connection authenticated with this connector ID; this one stops."""


class TurnCancelReason(StrEnum):
    PARTICIPANT = "participant"
    THREAD_CLOSED = "thread_closed"
    HOST_CHANGED = "host_changed"
    TIMEOUT = "timeout"


class AgentSessionCloseReason(StrEnum):
    THREAD_SAVED = "thread_saved"
    THREAD_CLOSED = "thread_closed"
    HOST_CHANGED = "host_changed"
    SETTINGS_CHANGED = "settings_changed"
    RESET = "reset"
    TOKEN_EXPIRING = "token_expiring"  # noqa: S105 - a reason, not a token


class AuthChallenge(ProtocolModel):
    nonce: Base64UrlValue
    """32 fresh random bytes."""
    server_origin: ServerOrigin
    server_time: Timestamp
    protocol_versions: Annotated[list[ProtocolVersion], Field(min_length=1)]


class ConnectionWelcome(ProtocolModel):
    connection_id: UuidV7
    protocol_version: ProtocolVersion
    user_id: UuidV7
    heartbeat_interval_seconds: Annotated[int, Field(ge=1)]
    missed_heartbeats_before_offline: Annotated[int, Field(ge=1)]
    maximum_frame_bytes: Annotated[int, Field(ge=1)]
    mcp_endpoint_url: Annotated[str, Field(pattern=r"^https?://\S+$")]
    features: list[FeatureName]
    server_time: Timestamp


class ConnectionClosing(ProtocolModel):
    reason: ClosingReason
    reconnect_after_seconds: Annotated[int, Field(ge=0)] | None


class CapabilitiesRefresh(ProtocolModel):
    agent_id: LocalName | None
    """`null`: refresh every agent."""


class TurnCancel(ProtocolModel):
    turn_id: UuidV7
    reason: TurnCancelReason


class TurnFinishedAck(ProtocolModel):
    turn_id: UuidV7
    entry_number: Annotated[int, Field(ge=1)]
    """The number of the `turn_finished` entry."""


class AgentSessionClose(ProtocolModel):
    session_key: UuidV7
    reason: AgentSessionCloseReason


class HeartbeatAck(ProtocolModel):
    server_time: Timestamp


class ConnectionRejectedPayload(ProtocolModel):
    problem: Problem


class AuthChallengeMessage(ProtocolMessage):
    type: Literal["auth.challenge"]
    payload: AuthChallenge


class ConnectionWelcomeMessage(ProtocolMessage):
    type: Literal["connection.welcome"]
    payload: ConnectionWelcome


class ConnectionRejectedMessage(ProtocolMessage):
    type: Literal["connection.rejected"]
    payload: ConnectionRejectedPayload


class ConnectionClosingMessage(ProtocolMessage):
    type: Literal["connection.closing"]
    payload: ConnectionClosing


class ConnectorHelloAckMessage(ProtocolMessage):
    type: Literal["connector.hello.ack"]
    payload: EmptyPayload


class CapabilitiesChangedAckMessage(ProtocolMessage):
    type: Literal["capabilities.changed.ack"]
    payload: EmptyPayload


class CapabilitiesRefreshMessage(ProtocolMessage):
    type: Literal["capabilities.refresh"]
    payload: CapabilitiesRefresh


class TurnStartMessage(ProtocolMessage):
    """Reliable: re-sent until `turn.accepted`, `turn.rejected` or `turn.status`."""

    type: Literal["turn.start"]
    payload: TurnStartPayload


class TurnCancelMessage(ProtocolMessage):
    """Reliable: re-sent until `turn.cancel.ack`."""

    type: Literal["turn.cancel"]
    payload: TurnCancel


class TurnFinishedAckMessage(ProtocolMessage):
    type: Literal["turn.finished.ack"]
    payload: TurnFinishedAck


class AgentSessionCloseMessage(ProtocolMessage):
    """Reliable: re-sent until `agent_session.closed`."""

    type: Literal["agent_session.close"]
    payload: AgentSessionClose


class WorkspaceChangedMessage(ProtocolMessage):
    """Feature `workspaces/1`."""

    type: Literal["workspace.changed"]
    payload: WorkspaceChanged


class WorkspaceSourceMovedMessage(ProtocolMessage):
    """Feature `workspaces/1`."""

    type: Literal["workspace.source_moved"]
    payload: WorkspaceSourceMoved


class PageOpenMessage(ProtocolMessage):
    """Feature `pages/1`. Lossy: answered once with `page.opened`, never repeated."""

    type: Literal["page.open"]
    payload: PageOpen


class DraftReadMessage(ProtocolMessage):
    """Feature `run_boxes/1`: the agent checks or submits its step's draft (T-3b). Lossy:
    answered once with `draft.read.answer`, never repeated."""

    type: Literal["draft.read"]
    payload: DraftRead


class AgentSignInStartMessage(ProtocolMessage):
    """Feature `agent_sign_in/1`. Lossy: answered once with `agent_sign_in.started`, never
    repeated."""

    type: Literal["agent_sign_in.start"]
    payload: AgentSignInRequest


class AgentSignOutStartMessage(ProtocolMessage):
    """Feature `agent_sign_out/1`. Lossy: answered once with `agent_sign_out.started`, never
    repeated."""

    type: Literal["agent_sign_out.start"]
    payload: AgentSignOutRequest


class AgentProgramUseTestedMessage(ProtocolMessage):
    """Feature `agent_programs/1`: the PC owner chose "Use the tested program" for one agent
    (ADR-0046 D-5). Lossy: answered once with `agent_program.chosen`, never repeated."""

    type: Literal["agent_program.use_tested"]
    payload: AgentProgramRequest


class ToolApprovalAnswerMessage(ProtocolMessage):
    """Feature `tool_approvals/1`: the PC owner's answer in the web app to a waiting tool
    version. Lossy: answered once with `tool_approval.answered`, never repeated."""

    type: Literal["tool_approval.answer"]
    payload: ToolApprovalAnswer


class UpdateInstallMessage(ProtocolMessage):
    """Feature `updates/1`: the PC owner chose Update on the Connectors page (F159). Lossy,
    never answered: the connector passes it to its tray, which installs only a newer release
    signed with the key it was built with."""

    type: Literal["update.install"]
    payload: EmptyPayload


class HeartbeatAckMessage(ProtocolMessage):
    type: Literal["heartbeat.ack"]
    payload: HeartbeatAck


class ConnectorRevokedMessage(ProtocolMessage):
    """Then close 4403; the connector stops."""

    type: Literal["connector.revoked"]
    payload: EmptyPayload


ServerToConnectorMessage = Annotated[
    AuthChallengeMessage
    | ConnectionWelcomeMessage
    | ConnectionRejectedMessage
    | ConnectionClosingMessage
    | ConnectorHelloAckMessage
    | CapabilitiesChangedAckMessage
    | CapabilitiesRefreshMessage
    | TurnStartMessage
    | TurnCancelMessage
    | TurnFinishedAckMessage
    | AgentSessionCloseMessage
    | WorkspaceChangedMessage
    | WorkspaceSourceMovedMessage
    | PageOpenMessage
    | DraftReadMessage
    | AgentSignInStartMessage
    | AgentSignOutStartMessage
    | AgentProgramUseTestedMessage
    | ToolApprovalAnswerMessage
    | UpdateInstallMessage
    | HeartbeatAckMessage
    | ConnectorRevokedMessage
    | ErrorMessage,
    Field(discriminator="type"),
]
