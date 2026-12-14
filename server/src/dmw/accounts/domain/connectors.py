"""Connector devices and their pairing by device authorization (ADR-0009, RFC 8628).

A connector on a user's PC makes an Ed25519 key pair and asks for a device authorization
with its public key. The user, logged in in the browser, approves the short user code;
that creates the connector device. From then on the connector signs a fresh server
challenge on every connection. Only public keys and digests of codes are stored.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import secrets
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self, override

from dmw.accounts.domain.credentials import TokenDigest
from dmw.accounts.domain.values import invalid_value
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.accounts.domain.identifiers import DeviceAuthorizationId, PairingTicketId, SessionId
    from dmw.kernel.ids import ConnectorId, ItemId, UserId

ED25519_PUBLIC_KEY_BYTES: Final = 32
ED25519_SIGNATURE_BYTES: Final = 64
USER_CODE_ALPHABET: Final = "BCDFGHJKLMNPQRSTVWXZ"
"""RFC 8628 §6.1: consonants only, so no word forms and no 0/O or 1/I confusion."""
USER_CODE_LENGTH: Final = 8
_USER_CODE_GROUP: Final = 4
_FINGERPRINT_BYTES: Final = 16
_FINGERPRINT_GROUP: Final = 4
CONNECTOR_AUTHENTICATION_CONTEXT: Final = "dmw-connector-auth/1"
"""First line of what a connector signs (connector-protocol.md, Authentication)."""


def decoded_base64url(text: str, *, field_name: str, expected_bytes: int) -> bytes:
    """Base64url without padding, of exactly `expected_bytes` bytes."""
    try:
        raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (binascii.Error, ValueError) as error:
        raise invalid_value(
            field=field_name, rule="base64url", message=f"The {field_name} is not base64url."
        ) from error
    if len(raw) != expected_bytes or base64.urlsafe_b64encode(raw).rstrip(b"=").decode() != text:
        raise invalid_value(
            field=field_name,
            rule="length",
            message=f"The {field_name} is {expected_bytes} bytes in base64url without padding.",
        )
    return raw


@dataclass(frozen=True, slots=True)
class DevicePublicKey:
    """A connector's Ed25519 public key: the only key material the server holds."""

    raw: bytes = field(repr=False)

    @classmethod
    def parse(cls, text: str) -> Self:
        return cls(
            decoded_base64url(
                text, field_name="public_key", expected_bytes=ED25519_PUBLIC_KEY_BYTES
            )
        )

    @property
    def text(self) -> str:
        return base64.urlsafe_b64encode(self.raw).rstrip(b"=").decode()

    @property
    def fingerprint(self) -> str:
        """The first 16 bytes of the key's SHA-256 in hexadecimal groups of four, for people
        to compare with what their connector shows."""
        digest = hashlib.sha256(self.raw).hexdigest()[: _FINGERPRINT_BYTES * 2]
        return ":".join(
            digest[start : start + _FINGERPRINT_GROUP]
            for start in range(0, len(digest), _FINGERPRINT_GROUP)
        )


@dataclass(frozen=True, slots=True)
class UserCode:
    """The short code the user approves, normalised: eight letters of the alphabet."""

    letters: str = field(repr=False)

    def __post_init__(self) -> None:
        if len(self.letters) != USER_CODE_LENGTH or any(
            letter not in USER_CODE_ALPHABET for letter in self.letters
        ):
            raise invalid_value(
                field="user_code",
                rule="format",
                message="A user code is eight letters such as WDJB-MJHT.",
            )

    @classmethod
    def generate(cls) -> Self:
        return cls("".join(secrets.choice(USER_CODE_ALPHABET) for _ in range(USER_CODE_LENGTH)))

    @classmethod
    def parse(cls, text: str) -> Self:
        """Accepts any case, with or without the hyphen and spaces."""
        return cls(text.upper().replace("-", "").replace(" ", ""))

    @property
    def display(self) -> str:
        return f"{self.letters[:_USER_CODE_GROUP]}-{self.letters[_USER_CODE_GROUP:]}"

    def digest(self) -> TokenDigest:
        return TokenDigest(hashlib.sha256(self.letters.encode("ascii")).hexdigest())

    @override
    def __str__(self) -> str:
        return self.display


def checked_device_text(text: str, *, field_name: str, maximum_length: int) -> str:
    """A label, platform or version: one line of printable text, trimmed, bounded."""
    if not text or text != text.strip() or len(text) > maximum_length:
        raise invalid_value(
            field=field_name,
            rule="length",
            message=f"The {field_name} has 1 to {maximum_length} characters without surrounding "
            "spaces.",
        )
    if not text.isprintable():
        raise invalid_value(
            field=field_name,
            rule="printable",
            message=f"The {field_name} must not contain control characters.",
        )
    return text


@dataclass(frozen=True, slots=True, kw_only=True)
class DeviceDescription:
    """What a connector says about itself when it asks to be paired. Shown to the user
    before they approve (RFC 8628 §5.4, remote phishing)."""

    public_key: DevicePublicKey
    label: str
    platform_os: str
    platform_arch: str
    connector_version: str

    def __post_init__(self) -> None:
        checked_device_text(self.label, field_name="label", maximum_length=80)
        checked_device_text(self.platform_os, field_name="platform.os", maximum_length=32)
        checked_device_text(self.platform_arch, field_name="platform.arch", maximum_length=32)
        checked_device_text(
            self.connector_version, field_name="connector_version", maximum_length=50
        )


class DeviceAuthorizationState(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    EXPIRED = "expired"
    """Never stored: observed when a pending authorization reaches its expiry."""


class DeviceAuthorizationEvent(StrEnum):
    APPROVE = "approve"
    DENY = "deny"
    EXPIRE = "expire"


DEVICE_AUTHORIZATION_STATE_MACHINE: Final = StateMachine[
    DeviceAuthorizationState, DeviceAuthorizationEvent
](
    name="device_authorization",
    transitions=[
        Transition(
            DeviceAuthorizationState.PENDING,
            DeviceAuthorizationEvent.APPROVE,
            DeviceAuthorizationState.APPROVED,
        ),
        Transition(
            DeviceAuthorizationState.PENDING,
            DeviceAuthorizationEvent.DENY,
            DeviceAuthorizationState.DENIED,
        ),
        Transition(
            DeviceAuthorizationState.PENDING,
            DeviceAuthorizationEvent.EXPIRE,
            DeviceAuthorizationState.EXPIRED,
        ),
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class DeviceAuthorization:
    id: DeviceAuthorizationId
    device: DeviceDescription
    stored_state: DeviceAuthorizationState
    created_at: datetime
    expires_at: datetime
    last_polled_at: datetime | None
    decided_by: UserId | None
    decided_at: datetime | None
    connector_id: ConnectorId | None
    """Set on approval: the connector device it created."""

    def observed_state(self, now: datetime) -> DeviceAuthorizationState:
        if self.stored_state is DeviceAuthorizationState.PENDING and now >= self.expires_at:
            return DEVICE_AUTHORIZATION_STATE_MACHINE.apply(
                DeviceAuthorizationState.PENDING, DeviceAuthorizationEvent.EXPIRE
            )
        return self.stored_state


class DevicePollStatus(StrEnum):
    """What a connector learns when it polls (RFC 8628 §3.5)."""

    PENDING = "pending"
    SLOW_DOWN = "slow_down"
    APPROVED = "approved"
    DENIED = "denied"
    EXPIRED = "expired"


class PairingTicketState(StrEnum):
    PENDING = "pending"
    USED = "used"
    """A connector paired with it."""
    SUPERSEDED = "superseded"
    """The account made a newer one: only the newest counts."""
    EXPIRED = "expired"
    """Never stored: observed when a pending ticket reaches its expiry."""


class TicketRefusal(StrEnum):
    """Why a pairing ticket counted for nothing, for the server's log only: the connector
    gets one answer for every case, so a guess learns nothing (F122)."""

    NOT_A_TICKET = "not_a_ticket"
    UNKNOWN = "unknown"
    """No ticket has this digest: not one this server made, or changed on its way."""
    SUPERSEDED = "superseded"
    USED = "used"
    EXPIRED = "expired"
    SESSION_ENDED = "session_ended"
    """The browser session that made it was signed out, revoked or expired."""
    ACCOUNT_INACTIVE = "account_inactive"


class PairingTicketEvent(StrEnum):
    USE = "use"
    SUPERSEDE = "supersede"
    EXPIRE = "expire"


PAIRING_TICKET_STATE_MACHINE: Final = StateMachine[PairingTicketState, PairingTicketEvent](
    name="pairing_ticket",
    transitions=[
        Transition(PairingTicketState.PENDING, PairingTicketEvent.USE, PairingTicketState.USED),
        Transition(
            PairingTicketState.PENDING,
            PairingTicketEvent.SUPERSEDE,
            PairingTicketState.SUPERSEDED,
        ),
        Transition(
            PairingTicketState.PENDING, PairingTicketEvent.EXPIRE, PairingTicketState.EXPIRED
        ),
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class PairingTicket:
    """The account's approval, made ahead in its own signed-in page, of pairing the PC that
    its "Connect this PC" link opens on (F122). The link hands it to the connector app, whose
    dialog shows the server and this account before the person connects; the connector then
    starts its device authorization with it, approved at once. One use, short-lived, and only
    the account's newest counts. It holds no more than any approval in that browser could, so
    it is the account's to make, never a project's or an administrator's."""

    id: PairingTicketId
    user_id: UserId
    stored_state: PairingTicketState
    issued_at: datetime
    expires_at: datetime
    finished_at: datetime | None
    session_id: SessionId
    """The browser session that made it: it counts only while that session does, so a sign-out,
    a password reset or a disable ends it for good."""
    connector_id: ConnectorId | None
    """Set on use: the connector it paired, so the browser that made it can mark that PC as
    the one it is on (W-06)."""

    def observed_state(self, now: datetime) -> PairingTicketState:
        if self.stored_state is PairingTicketState.PENDING and now >= self.expires_at:
            return PAIRING_TICKET_STATE_MACHINE.apply(
                PairingTicketState.PENDING, PairingTicketEvent.EXPIRE
            )
        return self.stored_state


class ConnectorDeviceState(StrEnum):
    ACTIVE = "active"
    REVOKED = "revoked"


class ConnectorDeviceEvent(StrEnum):
    REVOKE = "revoke"


class ToolApprovalMode(StrEnum):
    """Whether a new tool or SDK version runs on the PC without asking: its owner's setting in
    the web app (Johannes, 3 Nov 18:47). Built provisionally, awaiting acceptance."""

    AUTOMATIC = "automatic"
    """Runs without asking; a version its owner declined stays declined. The default."""
    ASK_IN_APP = "ask_in_app"
    """Asks in the web app's Run; the PC prompts nothing."""


CONNECTOR_DEVICE_STATE_MACHINE: Final = StateMachine[ConnectorDeviceState, ConnectorDeviceEvent](
    name="connector_device",
    transitions=[
        Transition(
            ConnectorDeviceState.ACTIVE, ConnectorDeviceEvent.REVOKE, ConnectorDeviceState.REVOKED
        )
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ConnectorDevice:
    """A paired connector: one user's PC, known by its public key."""

    id: ConnectorId
    user_id: UserId
    device: DeviceDescription
    authorization_id: DeviceAuthorizationId
    state: ConnectorDeviceState
    paired_at: datetime
    revoked_at: datetime | None
    revoked_by: UserId | None
    given_name: str | None = None
    """The name its owner gave the PC (F78); `None` until they rename it."""
    tool_approval: ToolApprovalMode = ToolApprovalMode.AUTOMATIC
    """Its owner's tool approval setting; a record stored before it reads `automatic`."""
    switched_off_tools: tuple[SwitchedOffTool, ...] = ()
    """The tools its owner switched off on this PC, every version of each; a record stored
    before it reads as none (Johannes, 14 Dec 13:35)."""

    def __post_init__(self) -> None:
        if self.given_name is not None:
            checked_device_text(
                self.given_name, field_name="name", maximum_length=MAXIMUM_PC_NAME_LENGTH
            )

    @property
    def display_name(self) -> str:
        """The name every view shows: the one its owner gave, else the computer's own."""
        return self.given_name if self.given_name is not None else self.device.label


MAXIMUM_PC_NAME_LENGTH = 80
"""As long as a computer's own name may be."""

MAXIMUM_SWITCHED_OFF_TOOLS: Final = 200
"""How many tools one PC may have switched off; a bound on the record, not a choice."""
MAXIMUM_TOOL_NAME_LENGTH: Final = 200


@dataclass(frozen=True, slots=True)
class SwitchedOffTool:
    """A tool its PC's owner switched off there (Johannes, 14 Dec 13:20: "select that they opt in
    and out of tools under their preferences"): no version of it runs on that PC. `name` is the
    tool's name when it was switched off, so the PC's settings name it without reading the
    project."""

    item_id: ItemId
    name: str

    def __post_init__(self) -> None:
        checked_device_text(self.name, field_name="name", maximum_length=MAXIMUM_TOOL_NAME_LENGTH)


def checked_switched_off_tools(tools: Sequence[SwitchedOffTool]) -> tuple[SwitchedOffTool, ...]:
    """`tools` once each, in the order given, within the bound."""
    unique = tuple({tool.item_id: tool for tool in tools}.values())
    if len(unique) > MAXIMUM_SWITCHED_OFF_TOOLS:
        raise invalid_value(
            field="switched_off_tools",
            rule="maximum_count",
            message=f"At most {MAXIMUM_SWITCHED_OFF_TOOLS} tools can be switched off on one PC.",
        )
    return unique


def connector_signing_input(*, server_origin: str, connector_id: ConnectorId, nonce: str) -> bytes:
    """The bytes a connector signs to authenticate: context, origin, connector ID and the
    challenge's nonce, one per line. Bound to this server and to this one challenge."""
    return f"{CONNECTOR_AUTHENTICATION_CONTEXT}\n{server_origin}\n{connector_id}\n{nonce}".encode()
