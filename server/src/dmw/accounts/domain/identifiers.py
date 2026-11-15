"""Identifier kinds that only accounts and projects use. Shared kinds (`UserId`,
`ProjectId`, `ItemId`) live in `dmw.kernel.ids`."""

from __future__ import annotations

import hashlib
import uuid
from typing import Final, final

from dmw.kernel.ids import TypedIdentifier

_DERIVED_NAMESPACE: Final = "permission_groups_r3"
"""Hashed into every derived identifier. Records stored since the move to groups as permission
sets (permissions revision 3) carry identifiers derived with it, so it never changes."""
_DERIVED_AT_MILLISECONDS: Final = 1_793_491_200_000
"""2026-11-01T00:00:00Z, the time part of every derived identifier."""


def derived_id[Identifier: TypedIdentifier](kind: type[Identifier], seed: str) -> Identifier:
    """A UUIDv7 identifier of `kind` that depends on `seed` only: the same record each time."""
    random_bits = int.from_bytes(
        hashlib.sha256(f"{_DERIVED_NAMESPACE}/{seed}".encode()).digest()[:10]
    )
    value = (_DERIVED_AT_MILLISECONDS << 80) | random_bits
    value = (value & ~(0xF << 76)) | (0x7 << 76)  # version 7
    value = (value & ~(0x3 << 62)) | (0x2 << 62)  # RFC 4122 variant
    return kind(uuid.UUID(int=value))


@final
class InvitationId(TypedIdentifier):
    __slots__ = ()


@final
class JoinLinkId(TypedIdentifier):
    """One shareable link into a project's group (#192.2)."""

    __slots__ = ()


@final
class SessionId(TypedIdentifier):
    __slots__ = ()


@final
class AccessRequestId(TypedIdentifier):
    """One request for a permission (GS-8)."""

    __slots__ = ()


@final
class CuratorAssignmentId(TypedIdentifier):
    __slots__ = ()


@final
class DeviceAuthorizationId(TypedIdentifier):
    """One request of a connector to be paired (RFC 8628 device authorization)."""

    __slots__ = ()


@final
class PairingTicketId(TypedIdentifier):
    """One "Connect this PC" link's approval of a pairing, made ahead (F122)."""

    __slots__ = ()


@final
class ScopedTokenId(TypedIdentifier):
    """One token for the MCP endpoint, scoped to one agent session of one Thread."""

    __slots__ = ()


@final
class CompanionLinkId(TypedIdentifier):
    """One link between a DMW account and its pseudonymous subject in a companion app."""

    __slots__ = ()


@final
class EmailTokenId(TypedIdentifier):
    """One emailed link: an email verification or a password reset."""

    __slots__ = ()


@final
class PermissionEventId(TypedIdentifier):
    """One recorded grant or revocation of a project permission (Q-67)."""

    __slots__ = ()


@final
class GroupId(TypedIdentifier):
    """One permission group, of the installation or of one project (F18)."""

    __slots__ = ()


@final
class GroupMembershipId(TypedIdentifier):
    """One person's place in one group (F18)."""

    __slots__ = ()
