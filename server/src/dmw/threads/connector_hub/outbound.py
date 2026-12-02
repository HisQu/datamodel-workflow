"""Building the server's messages: one envelope, a fresh message ID, the server's clock."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.ids import generate_uuid7
from dmw.threads.protocol.agent_program_messages import AgentProgramRequest
from dmw.threads.protocol.agent_sign_in_messages import AgentSignInRequest
from dmw.threads.protocol.codec import (
    encode_server_message,
    problem_about_message,
)
from dmw.threads.protocol.envelope import ErrorMessage, ProblemPayload
from dmw.threads.protocol.page_messages import PageOpen
from dmw.threads.protocol.server_messages import (
    AgentProgramUseTestedMessage,
    AgentSessionClose,
    AgentSessionCloseMessage,
    AgentSessionCloseReason,
    AgentSignInStartMessage,
    AgentSignOutStartMessage,
    AuthChallenge,
    AuthChallengeMessage,
    CapabilitiesChangedAckMessage,
    CapabilitiesRefresh,
    CapabilitiesRefreshMessage,
    ClosingReason,
    ConnectionClosing,
    ConnectionClosingMessage,
    ConnectionRejectedMessage,
    ConnectionRejectedPayload,
    ConnectionWelcome,
    ConnectionWelcomeMessage,
    ConnectorHelloAckMessage,
    ConnectorRevokedMessage,
    DraftReadMessage,
    HeartbeatAck,
    HeartbeatAckMessage,
    PageOpenMessage,
    ToolApprovalAnswerMessage,
    TurnCancel,
    TurnCancelMessage,
    TurnCancelReason,
    TurnFinishedAck,
    TurnFinishedAckMessage,
    TurnStartMessage,
    UpdateInstallMessage,
    WorkspaceChangedMessage,
    WorkspaceSourceMovedMessage,
)
from dmw.threads.protocol.values import (
    PROTOCOL_NAME,
    EmptyPayload,
    format_timestamp,
)

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.errors import DmwError
    from dmw.threads.protocol.agent_sign_out_messages import AgentSignOutRequest
    from dmw.threads.protocol.draft_messages import DraftRead
    from dmw.threads.protocol.page_messages import PageSection
    from dmw.threads.protocol.tool_approval_messages import ToolApprovalAnswer
    from dmw.threads.protocol.tool_runs import ToolRunStart
    from dmw.threads.protocol.turns import TurnStart
    from dmw.threads.protocol.workspace_messages import (
        WorkspaceChanged,
        WorkspaceSourceMoved,
    )

EMPTY: Final = EmptyPayload()


def _envelope(now: datetime, in_reply_to: str | None) -> dict[str, object]:
    return {
        "protocol": PROTOCOL_NAME,
        "message_id": str(generate_uuid7()),
        "sent_at": format_timestamp(now),
        "in_reply_to": in_reply_to,
    }


def auth_challenge(now: datetime, *, nonce: str, origin: str, versions: list[int]) -> str:
    return encode_server_message(
        AuthChallengeMessage.model_validate(
            {
                **_envelope(now, None),
                "type": "auth.challenge",
                "payload": AuthChallenge(
                    nonce=nonce,
                    server_origin=origin,
                    server_time=format_timestamp(now),
                    protocol_versions=versions,
                ),
            }
        )
    )


def welcome(now: datetime, payload: ConnectionWelcome, in_reply_to: str) -> str:
    return encode_server_message(
        ConnectionWelcomeMessage.model_validate(
            {**_envelope(now, in_reply_to), "type": "connection.welcome", "payload": payload}
        )
    )


def rejected(now: datetime, error: DmwError, about: str) -> str:
    return encode_server_message(
        ConnectionRejectedMessage.model_validate(
            {
                **_envelope(now, about),
                "type": "connection.rejected",
                "payload": ConnectionRejectedPayload(
                    problem=problem_about_message(error, message_id=about)
                ),
            }
        )
    )


def closing(now: datetime, reason: ClosingReason, reconnect_after: int | None) -> str:
    return encode_server_message(
        ConnectionClosingMessage.model_validate(
            {
                **_envelope(now, None),
                "type": "connection.closing",
                "payload": ConnectionClosing(
                    reason=reason, reconnect_after_seconds=reconnect_after
                ),
            }
        )
    )


def revoked(now: datetime) -> str:
    return encode_server_message(
        ConnectorRevokedMessage.model_validate(
            {**_envelope(now, None), "type": "connector.revoked", "payload": EMPTY}
        )
    )


def hello_ack(now: datetime, in_reply_to: str) -> str:
    return encode_server_message(
        ConnectorHelloAckMessage.model_validate(
            {**_envelope(now, in_reply_to), "type": "connector.hello.ack", "payload": EMPTY}
        )
    )


def capabilities_ack(now: datetime, in_reply_to: str) -> str:
    return encode_server_message(
        CapabilitiesChangedAckMessage.model_validate(
            {**_envelope(now, in_reply_to), "type": "capabilities.changed.ack", "payload": EMPTY}
        )
    )


def heartbeat_ack(now: datetime, in_reply_to: str) -> str:
    return encode_server_message(
        HeartbeatAckMessage.model_validate(
            {
                **_envelope(now, in_reply_to),
                "type": "heartbeat.ack",
                "payload": HeartbeatAck(server_time=format_timestamp(now)),
            }
        )
    )


def turn_start(now: datetime, payload: TurnStart | ToolRunStart, message_id: str) -> str:
    """`message_id` is the one the turn's record granted the frame under (`last_start`)."""
    envelope = {**_envelope(now, None), "message_id": message_id}
    return encode_server_message(
        TurnStartMessage.model_validate({**envelope, "type": "turn.start", "payload": payload})
    )


def turn_cancel(now: datetime, turn_id: str, reason: TurnCancelReason) -> tuple[str, str]:
    """The frame and its message ID, which the connector's `turn.cancel.ack` answers."""
    envelope = _envelope(now, None)
    frame = encode_server_message(
        TurnCancelMessage.model_validate(
            {
                **envelope,
                "type": "turn.cancel",
                "payload": TurnCancel(turn_id=turn_id, reason=reason),
            }
        )
    )
    return frame, str(envelope["message_id"])


def turn_finished_ack(now: datetime, turn_id: str, entry_number: int, in_reply_to: str) -> str:
    return encode_server_message(
        TurnFinishedAckMessage.model_validate(
            {
                **_envelope(now, in_reply_to),
                "type": "turn.finished.ack",
                "payload": TurnFinishedAck(turn_id=turn_id, entry_number=entry_number),
            }
        )
    )


def session_close(now: datetime, session_key: str, reason: AgentSessionCloseReason) -> str:
    return encode_server_message(
        AgentSessionCloseMessage.model_validate(
            {
                **_envelope(now, None),
                "type": "agent_session.close",
                "payload": AgentSessionClose(session_key=session_key, reason=reason),
            }
        )
    )


def close_reason_of(stored: str | None) -> AgentSessionCloseReason:
    """The reason a session's record keeps, as `session_close` sends it again."""
    try:
        return AgentSessionCloseReason(stored or AgentSessionCloseReason.RESET.value)
    except ValueError:
        return AgentSessionCloseReason.RESET


def capabilities_refresh(now: datetime, agent_id: str | None) -> str:
    return encode_server_message(
        CapabilitiesRefreshMessage.model_validate(
            {
                **_envelope(now, None),
                "type": "capabilities.refresh",
                "payload": CapabilitiesRefresh.model_validate({"agent_id": agent_id}),
            }
        )
    )


def workspace_changed(now: datetime, payload: WorkspaceChanged) -> str:
    return encode_server_message(
        WorkspaceChangedMessage.model_validate(
            {**_envelope(now, None), "type": "workspace.changed", "payload": payload}
        )
    )


def workspace_source_moved(now: datetime, payload: WorkspaceSourceMoved) -> str:
    return encode_server_message(
        WorkspaceSourceMovedMessage.model_validate(
            {**_envelope(now, None), "type": "workspace.source_moved", "payload": payload}
        )
    )


def update_install(now: datetime) -> str:
    return encode_server_message(
        UpdateInstallMessage.model_validate(
            {**_envelope(now, None), "type": "update.install", "payload": EMPTY}
        )
    )


def page_open(now: datetime, section: PageSection) -> tuple[str, str]:
    """The frame and its message ID, which the connector's `page.opened` names."""
    envelope = _envelope(now, None)
    frame = encode_server_message(
        PageOpenMessage.model_validate(
            {**envelope, "type": "page.open", "payload": PageOpen(section=section)}
        )
    )
    return frame, str(envelope["message_id"])


def draft_read(now: datetime, payload: DraftRead) -> tuple[str, str]:
    """The frame and its message ID, which the connector's `draft.read.answer` names."""
    envelope = _envelope(now, None)
    frame = encode_server_message(
        DraftReadMessage.model_validate({**envelope, "type": "draft.read", "payload": payload})
    )
    return frame, str(envelope["message_id"])


def agent_sign_in_start(now: datetime, agent_id: str) -> tuple[str, str]:
    """The frame and its message ID, which the connector's `agent_sign_in.started` names."""
    envelope = _envelope(now, None)
    frame = encode_server_message(
        AgentSignInStartMessage.model_validate(
            {
                **envelope,
                "type": "agent_sign_in.start",
                "payload": AgentSignInRequest(agent_id=agent_id),
            }
        )
    )
    return frame, str(envelope["message_id"])


def agent_sign_out_start(now: datetime, request: AgentSignOutRequest) -> tuple[str, str]:
    """The frame and its message ID, which the connector's `agent_sign_out.started` names."""
    envelope = _envelope(now, None)
    frame = encode_server_message(
        AgentSignOutStartMessage.model_validate(
            {**envelope, "type": "agent_sign_out.start", "payload": request}
        )
    )
    return frame, str(envelope["message_id"])


def agent_program_use_tested(now: datetime, agent_id: str) -> tuple[str, str]:
    """The frame and its message ID, which the connector's `agent_program.chosen` names."""
    envelope = _envelope(now, None)
    frame = encode_server_message(
        AgentProgramUseTestedMessage.model_validate(
            {
                **envelope,
                "type": "agent_program.use_tested",
                "payload": AgentProgramRequest(agent_id=agent_id),
            }
        )
    )
    return frame, str(envelope["message_id"])


def tool_approval_answer(now: datetime, answer: ToolApprovalAnswer) -> tuple[str, str]:
    """The frame and its message ID, which the connector's `tool_approval.answered` names."""
    envelope = _envelope(now, None)
    frame = encode_server_message(
        ToolApprovalAnswerMessage.model_validate(
            {**envelope, "type": "tool_approval.answer", "payload": answer}
        )
    )
    return frame, str(envelope["message_id"])


def error(now: datetime, problem_error: DmwError, about: str) -> str:
    return encode_server_message(
        ErrorMessage.model_validate(
            {
                **_envelope(now, about),
                "type": "error",
                "payload": ProblemPayload(
                    problem=problem_about_message(problem_error, message_id=about)
                ),
            }
        )
    )
