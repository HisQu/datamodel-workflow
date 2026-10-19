"""Invitations: how a new person gets an account, optionally straight into a project."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.identifiers import InvitationId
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
    """What an invitation offers: an account with a role, optionally in a project."""

    email: EmailAddress
    account_role: AccountRole
    membership: InvitedMembership | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Invitation:
    id: InvitationId
    email: EmailAddress
    account_role: AccountRole
    membership: InvitedMembership | None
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
