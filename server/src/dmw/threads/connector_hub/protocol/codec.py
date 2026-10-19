"""Reading inbound frames and writing outbound ones (connector-protocol.md, Errors).

An inbound text frame ends in one of three ways:

- `DecodedConnectorMessage`: a valid message of a known type.
- `UnreadableFrame`: not JSON, or no valid envelope. Fatal: close 4400.
- `RejectedMessage`: a readable envelope whose type is unknown (`message_type_unsupported`)
  or whose payload does not match its schema (`protocol_message_invalid`). Not fatal:
  answer with an `error` message `in_reply_to` its ID, and keep the connection open.

Problems never echo the values that failed: payloads may hold prompts or outputs.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, get_args

from pydantic import TypeAdapter, ValidationError

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.connector_hub.protocol.connector_messages import ConnectorToServerMessage
from dmw.threads.connector_hub.protocol.envelope import ReceivedEnvelope
from dmw.threads.connector_hub.protocol.server_messages import ServerToConnectorMessage
from dmw.threads.connector_hub.protocol.values import (
    CONNECTOR_MESSAGE_INSTANCE_PREFIX,
    Problem,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.threads.connector_hub.protocol.envelope import ProtocolMessage
    from dmw.threads.connector_hub.protocol.turns import InputBlock

CONNECTOR_TO_SERVER_ADAPTER: Final = TypeAdapter[ConnectorToServerMessage](ConnectorToServerMessage)
SERVER_TO_CONNECTOR_ADAPTER: Final = TypeAdapter[ServerToConnectorMessage](ServerToConnectorMessage)


def _message_types_of(union: object) -> frozenset[str]:
    members, _discriminator = get_args(union)
    types: set[str] = set()
    for member in get_args(members):
        (literal_type,) = get_args(member.model_fields["type"].annotation)
        types.add(literal_type)
    return frozenset(types)


CONNECTOR_TO_SERVER_MESSAGE_TYPES: Final = _message_types_of(ConnectorToServerMessage)
SERVER_TO_CONNECTOR_MESSAGE_TYPES: Final = _message_types_of(ServerToConnectorMessage)


@dataclass(frozen=True, slots=True)
class DecodedConnectorMessage:
    message: ConnectorToServerMessage


@dataclass(frozen=True, slots=True)
class UnreadableFrame:
    """Close the connection with 4400."""

    reason: str


@dataclass(frozen=True, slots=True)
class RejectedMessage:
    """Answer with an `error` message about `envelope.message_id`."""

    envelope: ReceivedEnvelope
    error: DmwError


type DecodedFrame = DecodedConnectorMessage | UnreadableFrame | RejectedMessage


def decode_connector_frame(frame: str) -> DecodedFrame:
    try:
        raw: object = json.loads(frame)
    except json.JSONDecodeError:
        return UnreadableFrame("The frame is not JSON.")
    try:
        envelope = ReceivedEnvelope.model_validate(raw)
    except ValidationError:
        return UnreadableFrame("The frame has no valid message envelope.")
    if envelope.type not in CONNECTOR_TO_SERVER_MESSAGE_TYPES:
        return RejectedMessage(
            envelope,
            DmwError(
                ErrorCode.MESSAGE_TYPE_UNSUPPORTED,
                "The server does not take messages of this type from a connector.",
                details={"message_type": envelope.type},
            ),
        )
    try:
        return DecodedConnectorMessage(CONNECTOR_TO_SERVER_ADAPTER.validate_python(raw))
    except ValidationError as error:
        return RejectedMessage(envelope, _invalid_message_error(envelope.type, error))


def encode_server_message(message: ProtocolMessage) -> str:
    """The text frame of an outbound message."""
    return message.model_dump_json(by_alias=True)


def turn_input_digest(input_blocks: Sequence[InputBlock]) -> str:
    """`input_digest` of a `turn.start`: `sha256:` and the hexadecimal SHA-256 of the UTF-8
    bytes of the input's JSON Canonicalization Scheme form (RFC 8785): the list of
    `{"purpose", "text"}` objects with sorted keys, no whitespace, and non-ASCII characters
    as they are. The connector computes the same and rejects a mismatch."""
    canonical = json.dumps(
        [{"purpose": block.purpose.value, "text": block.text} for block in input_blocks],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return f"sha256:{hashlib.sha256(canonical.encode('utf-8')).hexdigest()}"


def problem_about_message(error: DmwError, *, message_id: str) -> Problem:
    """The kernel's problem shape for a problem about one message (connector-protocol.md,
    Errors). The cause is never included."""
    return Problem(
        problem_type=error.code.problem_type_uri,
        title=error.code.title,
        status=error.code.http_status.value,
        detail=error.message,
        instance=f"{CONNECTOR_MESSAGE_INSTANCE_PREFIX}{message_id}",
        code=error.code.identifier,
        request_id=message_id,
        details=dict(error.details),
    )


def _invalid_message_error(message_type: str, error: ValidationError) -> DmwError:
    problems: list[JsonValue] = [
        {"location": ".".join(str(part) for part in problem["loc"]), "problem": problem["msg"]}
        for problem in error.errors(include_input=False, include_url=False, include_context=False)
    ]
    return DmwError(
        ErrorCode.PROTOCOL_MESSAGE_INVALID,
        "The message does not match its schema.",
        details={"message_type": message_type, "problems": problems},
    )
