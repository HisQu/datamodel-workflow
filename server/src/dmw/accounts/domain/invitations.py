"""Invitations: how a new person gets an account, optionally straight into a project, and
into groups (F133). An account administrator's invitation approves the account."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from dmw.accounts.domain.access_views import OfferedAccess
    from dmw.accounts.domain.identifiers import GroupId, InvitationId
    from dmw.accounts.domain.projects import ProjectRole
    from dmw.accounts.domain.users import AccountRole
    from dmw.accounts.domain.values import EmailAddress
    from dmw.kernel.ids import ProjectId, UserId


class InvitationState(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REVOKED = "revoked"
    EXPIRED = "expired"
    """Observed when a pending invitation reaches its expiry; stored once it blocks a new
    invitation for the same email."""


class InvitationEvent(StrEnum):
    ACCEPT = "accept"
    REVOKE = "revoke"
    EXPIRE = "expire"


INVITATION_STATE_MACHINE: Final = StateMachine[InvitationState, InvitationEvent](
    name="invitation",
    transitions=[
        Transition(InvitationState.PENDING, InvitationEvent.ACCEPT, InvitationState.ACCEPTED),
        Transition(InvitationState.PENDING, InvitationEvent.REVOKE, InvitationState.REVOKED),
        Transition(InvitationState.PENDING, InvitationEvent.EXPIRE, InvitationState.EXPIRED),
    ],
)


@dataclass(frozen=True, slots=True)
class InvitedMembership:
    """The project and role an invitee joins on acceptance."""

    project_id: ProjectId
    role: ProjectRole


@dataclass(frozen=True, slots=True, kw_only=True)
class InvitationTerms:
    """What an invitation offers: an account with a role, optionally in a project, and the
    groups the person joins once the account is active."""

    email: EmailAddress
    account_role: AccountRole
    membership: InvitedMembership | None
    groups: frozenset[GroupId] = frozenset()
    """Installation groups from an account administrator; the named project's own groups
    from whoever manages its members."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Invitation:
    id: InvitationId
    email: EmailAddress
    account_role: AccountRole
    membership: InvitedMembership | None
    group_ids: frozenset[GroupId]
    approves_account: bool
    """Issued by an account administrator: accepting it needs no approval, only the email
    confirmed where the server sends mail (PP-D1, PP-D2, built provisionally)."""
    stored_state: InvitationState
    invited_by: UserId
    invited_at: datetime
    expires_at: datetime
    finished_at: datetime | None
    accepted_user_id: UserId | None

    def observed_state(self, now: datetime) -> InvitationState:
        """The state at `now`: a pending invitation past its expiry is expired."""
        if self.stored_state is InvitationState.PENDING and now >= self.expires_at:
            return INVITATION_STATE_MACHINE.apply(InvitationState.PENDING, InvitationEvent.EXPIRE)
        return self.stored_state


@dataclass(frozen=True, slots=True, kw_only=True)
class InvitationOffer:
    """What an invitation gives, in the names a person reads: shown to whoever holds its
    link before accepting, and to administrators beside the invitations and the accounts
    they made (F133)."""

    invitation: Invitation
    invited_by: str
    """The inviter's display name; empty if their account is gone."""
    project_name: str | None
    group_names: tuple[str, ...]
    """The groups that still exist, by name."""
    needs_approval: bool
    """The account it makes waits for an administrator, by the installation's policy and who
    issued it (`AccountOnboarding.invitation_needs_approval`)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class InvitationPreview:
    """What the holder of an invitation's link gets once active (F133): the offer, what they
    will hold in the invited project, and every group they join, the default ones included."""

    offer: InvitationOffer
    holding: OfferedAccess | None
    """In the invited project, through the starter group of its role and its groups; None
    without a project."""
    joins: tuple[str, ...]
    """The groups they join, by name."""
    names: Mapping[GroupId, str] = field(default_factory=dict)
    """The names of the groups `holding` names."""
