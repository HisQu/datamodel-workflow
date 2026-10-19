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
class MembershipId(TypedIdentifier):
    __slots__ = ()


@final
class CuratorAssignmentId(TypedIdentifier):
    __slots__ = ()
