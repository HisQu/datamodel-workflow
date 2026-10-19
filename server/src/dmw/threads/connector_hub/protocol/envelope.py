"""The envelope every message has, and the `error` message both sides send
(connector-protocol.md, Transport and framing)."""

from __future__ import annotations

from typing import Literal

from dmw.threads.connector_hub.protocol.values import (
    Problem,
    ProtocolModel,
    Timestamp,
    UuidV7,
)


class ProtocolMessage(ProtocolModel):
    """Envelope fields. Each message type adds its `type` literal and its `payload`."""

    protocol: Literal["dmw-connector/1"]
    message_id: UuidV7
    """Unique per sender; logged; the `request_id` of problems about this message."""
    sent_at: Timestamp
    """The sender's clock; informational."""
    in_reply_to: UuidV7 | None
    """The message this one answers."""


class ProblemPayload(ProtocolModel):
    problem: Problem


class ErrorMessage(ProtocolMessage):
    """A non-fatal problem with the message `in_reply_to`; the connection stays open.
    Sent in both directions."""

    type: Literal["error"]
    payload: ProblemPayload


class ReceivedEnvelope(ProtocolModel):
    """The envelope of any inbound frame, before its type is known. A frame that does
    not even parse as this is fatal (close 4400)."""

    protocol: str
    message_id: UuidV7
    type: str
    sent_at: str
    in_reply_to: UuidV7 | None
    payload: dict[str, object]
