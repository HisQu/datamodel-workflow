"""Join links (#192.2; Johannes, 13 Nov: "Yes, we should have sth like github here for managing
those too to be able to revoke later"): a shareable link into one of a project's groups, with an
expiry and a limit of uses, which whoever may manage the project's people can revoke at once.

A link is a second way to the same membership: joining puts a signed-in account into the group
with its maker's authority, checked again at the moment of joining, so it gives nothing the group
and its maker could not give. Only the SHA-256 of its secret is stored, as for invitations.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.values import invalid_value
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from dmw.accounts.domain.access_views import OfferedAccess
    from dmw.accounts.domain.identifiers import GroupId, JoinLinkId
    from dmw.accounts.domain.permission_sets import SystemGroup
    from dmw.kernel.ids import ProjectId, UserId

MINIMUM_JOIN_LINK_LIFETIME: Final = timedelta(hours=1)
MAXIMUM_JOIN_LINK_LIFETIME: Final = timedelta(days=90)
"""A link holds three months at most: a reusable secret should not live for good."""
MAXIMUM_JOIN_LINK_USES: Final = 1000


class JoinLinkState(StrEnum):
    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"
    """Never stored: observed when an active link reaches its expiry."""
    USED_UP = "used_up"
    """Never stored: observed when an active link has been used as often as it allows."""


class JoinLinkEvent(StrEnum):
    USE = "use"
    REVOKE = "revoke"
    EXPIRE = "expire"
    USE_UP = "use_up"


JOIN_LINK_STATE_MACHINE: Final = StateMachine[JoinLinkState, JoinLinkEvent](
    name="join_link",
    transitions=[
        Transition(JoinLinkState.ACTIVE, JoinLinkEvent.USE, JoinLinkState.ACTIVE),
        Transition(JoinLinkState.ACTIVE, JoinLinkEvent.REVOKE, JoinLinkState.REVOKED),
        Transition(JoinLinkState.ACTIVE, JoinLinkEvent.EXPIRE, JoinLinkState.EXPIRED),
        Transition(JoinLinkState.ACTIVE, JoinLinkEvent.USE_UP, JoinLinkState.USED_UP),
        # A manager may end any link not revoked yet for good, used up or expired too.
        Transition(JoinLinkState.USED_UP, JoinLinkEvent.REVOKE, JoinLinkState.REVOKED),
        Transition(JoinLinkState.EXPIRED, JoinLinkEvent.REVOKE, JoinLinkState.REVOKED),
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class JoinLinkTerms:
    """What a new link offers: one of the project's groups, until when and how often."""

    group_id: GroupId
    lifetime: timedelta
    maximum_uses: int

    def __post_init__(self) -> None:
        if not MINIMUM_JOIN_LINK_LIFETIME <= self.lifetime <= MAXIMUM_JOIN_LINK_LIFETIME:
            raise invalid_value(
                field="lifetime",
                rule="range",
                message="A join link holds between one hour and 90 days.",
            )
        if not 1 <= self.maximum_uses <= MAXIMUM_JOIN_LINK_USES:
            raise invalid_value(
                field="maximum_uses",
                rule="range",
                message=f"A join link admits between 1 and {MAXIMUM_JOIN_LINK_USES} people.",
            )


@dataclass(frozen=True, slots=True, kw_only=True)
class JoinLink:
    id: JoinLinkId
    project_id: ProjectId
    group_id: GroupId
    made_by: UserId
    made_at: datetime
    expires_at: datetime
    maximum_uses: int
    uses: int
    revoked_by: UserId | None
    revoked_at: datetime | None
    joined: frozenset[UserId] = frozenset()
    """Accounts that used the link, one use each; none of them can use it again."""

    def observed_state(self, now: datetime) -> JoinLinkState:
        """The state at `now`: revoked first, then expired, then used up; else active."""
        if self.revoked_at is not None:
            return JoinLinkState.REVOKED
        if now >= self.expires_at:
            return JOIN_LINK_STATE_MACHINE.apply(JoinLinkState.ACTIVE, JoinLinkEvent.EXPIRE)
        if self.uses >= self.maximum_uses:
            return JOIN_LINK_STATE_MACHINE.apply(JoinLinkState.ACTIVE, JoinLinkEvent.USE_UP)
        return JoinLinkState.ACTIVE


@dataclass(frozen=True, slots=True, kw_only=True)
class ListedJoinLink:
    """A link as the project's Access page lists it, in names a person reads."""

    link: JoinLink
    made_by: str
    """The maker's display name; empty if their account is gone."""
    group_name: str
    """Empty if the group is gone."""


@dataclass(frozen=True, slots=True, kw_only=True)
class JoinLinkOffer:
    """What an active link offers its holder, before joining: the project, the group and what
    joining gives there, worked out as for an invitation (F133)."""

    link: JoinLink
    project_name: str
    group_name: str
    group_system: SystemGroup | None
    """Which of DMW's own groups it is, for the page to name it in its reader's language."""
    made_by: str
    holding: OfferedAccess
    """What the joiner would hold in the project through the group, as someone in no group yet."""
    names: Mapping[GroupId, str]
    """The names of the groups `holding` names."""
