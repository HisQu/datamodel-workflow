"""Value types every connector message uses: IDs, times, digests, names and problems.

Values on the wire are plain JSON strings and numbers with exact patterns, so the exported
JSON Schema says precisely what is valid and the connector validates the same rules
(connector-protocol.md, Transport and framing). The hub turns them into kernel types.

Every model ignores fields it does not know (`extra="ignore"`), on both sides: within a
major version fields are only ever added, as optional, and an older peer must accept them.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Annotated, Final, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    ValidationError,
    WithJsonSchema,
    model_validator,
)

from dmw.kernel.error_codes import ErrorCode

PROTOCOL_MAJOR_VERSION: Final = 1
PROTOCOL_NAME: Final = "dmw-connector/1"
"""The envelope's `protocol` value of major version 1."""
WEBSOCKET_SUBPROTOCOL: Final = "dmw-connector.v1"
CONNECTOR_MESSAGE_INSTANCE_PREFIX: Final = "urn:dmw:connector-message:"
"""A problem's `instance` on this socket names the message it is about."""

_UUID_V7_PATTERN: Final = r"^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
_TIMESTAMP_PATTERN: Final = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$"


class ProtocolModel(BaseModel):
    """Base of every protocol model: immutable, and tolerant of fields added later."""

    model_config = ConfigDict(frozen=True, extra="ignore", use_attribute_docstrings=True)


def _calendar_valid_timestamp(text: str) -> str:
    parse_timestamp(text)
    return text


UuidV7 = Annotated[str, StringConstraints(pattern=_UUID_V7_PATTERN)]
"""A UUIDv7 in canonical text form: lowercase, hyphenated."""

Timestamp = Annotated[
    str,
    StringConstraints(pattern=_TIMESTAMP_PATTERN),
    AfterValidator(_calendar_valid_timestamp),
    Field(examples=["2026-10-19T12:00:00.000Z"]),
]
"""RFC 3339 in UTC with milliseconds: `2026-10-19T12:00:00.000Z`."""

Sha256Digest = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
"""`sha256:` and 64 lowercase hexadecimal digits."""

Base64UrlValue = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]+$")]
"""Binary data in base64url without padding."""

LocalName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")]
"""A name the user chose in the connector's configuration: an agent, an API route, a
permission profile or a skill server. Names only, never paths."""

DEFAULT_PERMISSION_PROFILE: Final = "dmw_tools_only"
"""The permission profile every connector has built in, and the one a Run runs with until its
host picks another (connector.md CN-8; Q-46, decided: DMW's tools only, in an empty folder,
until the PC owner allows more). Its one name: the schema carries it as the default of
`PermissionProfileName`, and the connector names its built-in profile from there."""

PermissionProfileName = Annotated[
    LocalName, Field(json_schema_extra={"default": DEFAULT_PERMISSION_PROFILE})
]
"""The permission profile a turn runs with, by name (CN-8)."""

FeatureName = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,62}(/[1-9][0-9]{0,5})?$")
]
"""A protocol feature agreed in the handshake, such as `keychain` (M4) or `tool_runs/1`
(processes.md); a `/<n>` suffix versions a feature."""

ProtocolVersion = Annotated[int, Field(ge=1)]

ModelIdentifier = Annotated[str, StringConstraints(min_length=1, max_length=200)]
"""A provider's or agent's model ID, as it names it."""

ShortText = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class GtaComponent(ProtocolModel):
    """The pinned GTA that calls the providers of API-key routes (ADR-0020): its version,
    Git commit and the digest of its locked environment, so a turn names what ran it."""

    version: ShortText | None
    revision: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")] | None
    """The Git commit GTA was installed from; `null` when its metadata names none."""
    contract_version: Annotated[str, StringConstraints(pattern=r"^\d+\.\d+\.\d+$")]
    environment_digest: Sha256Digest
    """`sha256:` of the lock file: every package, its version and its hashes."""


ServerOrigin = Annotated[
    str,
    StringConstraints(pattern=r"^(https|http)://[a-z0-9.-]+(:[0-9]{1,5})?$"),
    Field(examples=["https://dmw.example.invalid"]),
]
"""Scheme, host and port, lowercase, without a trailing slash."""


def format_timestamp(moment: datetime) -> str:
    """The wire form of a timezone-aware time: UTC, milliseconds, `Z`."""
    return moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_timestamp(text: str) -> datetime:
    """A wire timestamp as a timezone-aware UTC time. Raises `ValueError` if invalid."""
    if re.fullmatch(_TIMESTAMP_PATTERN, text) is None:
        message = "a timestamp is RFC 3339 in UTC with milliseconds"
        raise ValueError(message)
    return datetime.fromisoformat(text)


def _registered_error_code(identifier: str) -> str:
    if identifier not in _ERROR_CODE_IDENTIFIERS:
        message = "not a code of DMW's error registry"
        raise ValueError(message)
    return identifier


_ERROR_CODE_IDENTIFIERS: Final = tuple(code.identifier for code in ErrorCode)

ErrorCodeIdentifier = Annotated[
    str,
    AfterValidator(_registered_error_code),
    WithJsonSchema({"type": "string", "enum": list(_ERROR_CODE_IDENTIFIERS)}),
]
"""A code of the kernel's error registry; the schema carries them as an enum, so a peer
cannot invent one."""


class Problem(ProtocolModel):
    """The kernel's problem details (RFC 9457) on this socket: `request_id` is the
    `message_id` the problem is about, and `instance` is
    `urn:dmw:connector-message:<message id>`."""

    model_config = ConfigDict(populate_by_name=True)

    problem_type: str = Field(alias="type", pattern=r"^urn:dmw:error:[a-z_]+$")
    title: str
    status: int = Field(ge=400, le=599)
    detail: str
    instance: str
    code: ErrorCodeIdentifier
    request_id: UuidV7
    details: dict[str, JsonValue]
    """Facts about this occurrence. A code the registry gives a cause type (`agent_failed`)
    must carry details of that type; they stay as sent, so the log keeps them unchanged."""

    @model_validator(mode="after")
    def _details_fit_their_code(self) -> Self:
        code = ErrorCode.of_identifier(self.code)
        cause = None if code is None else code.value.cause
        if cause is None:
            return self
        try:
            cause.model_validate(self.details)
        except ValidationError as error:
            # Names the fields only: their values may be the agent's own words (D-4).
            fields = sorted(
                {".".join(str(part) for part in item["loc"]) for item in error.errors()}
            )
            message = f"details do not fit the cause of {self.code}: {', '.join(fields)}"
            raise ValueError(message) from None
        return self


class EmptyPayload(ProtocolModel):
    """The payload of messages that carry nothing but their type: `{}`."""
