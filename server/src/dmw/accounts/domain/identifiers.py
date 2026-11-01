"""Identifier kinds that only accounts and projects use. Shared kinds (`UserId`,
`ProjectId`, `ItemId`) live in `dmw.kernel.ids`."""

from __future__ import annotations

from typing import final

from dmw.kernel.ids import TypedIdentifier


@final
class InvitationId(TypedIdentifier):
    __slots__ = ()


@final
class SessionId(TypedIdentifier):
    __slots__ = ()


@final
class AccessRequestId(TypedIdentifier):
    """One request for a permission (GS-8)."""

    __slots__ = ()


@final
class MembershipId(TypedIdentifier):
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


@final
class GroupGrantId(TypedIdentifier):
    """One role a project gives one group (F18)."""

    __slots__ = ()


@final
class GroupCurationId(TypedIdentifier):
    """The item kinds one project lets one group curate (F133)."""

    __slots__ = ()
