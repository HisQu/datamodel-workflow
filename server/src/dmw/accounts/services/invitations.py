"""Invitation-based sign-up (FR-ACCESS-1).

An administrator invites into the installation, optionally as an administrator; a project
administrator invites into their project. The acceptance token goes back to the inviter
(invitations send no mail). Accepting creates the account, and the
membership if the invitation names a project. The account must verify its email and
pass the installation approval policy before authenticating.

MongoDB runs without transactions here, so accepting is ordered: first the conditional
write that marks the invitation accepted (the commit point; exactly one concurrent caller
wins), then the account, then the membership. If the server fails in between, the
invitation stays accepted without an account. That is logged as an error, and an
administrator invites the same email again, which is allowed because no account and no
pending invitation exist for it.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.credentials import SecretToken, TokenPurpose
from dmw.accounts.domain.identifiers import InvitationId
from dmw.accounts.domain.invitations import (
    INVITATION_STATE_MACHINE,
    Invitation,
    InvitationEvent,
    InvitationState,
)
from dmw.accounts.domain.permissions import Action, InstallationResource, ProjectResource
from dmw.accounts.domain.projects import Membership
from dmw.accounts.domain.users import AccountRole, AccountState, User
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    already_exists,
    existing_project,
    lost_transition_error,
    not_found,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import InsertOutcome
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from datetime import datetime, timedelta

    from dmw.accounts.domain.credentials import Password, PasswordHash, PasswordPolicy
    from dmw.accounts.domain.invitations import InvitationTerms, InvitedMembership
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.values import DisplayName, EmailAddress
    from dmw.accounts.persistence.storage import AccountsStorage
    from dmw.accounts.ports import Clock, PasswordHasher
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.registration import RegistrationService

_logger: Final = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True, kw_only=True)
class IssuedInvitation:
    """A new invitation and its acceptance token. The token is shown once."""

    invitation: Invitation
    acceptance_token: SecretToken


@dataclass(frozen=True, slots=True, kw_only=True)
class AcceptedInvitation:
    user: User
    membership: Membership | None


@final
class InvitationService:
    __slots__ = (
        "_access",
        "_clock",
        "_hasher",
        "_history",
        "_lifetime",
        "_policy",
        "_registration",
        "_storage",
    )

    def __init__(  # noqa: PLR0913 - collaborators are injected by keyword
        self,
        *,
        storage: AccountsStorage,
        access: AccessControl,
        hasher: PasswordHasher,
        policy: PasswordPolicy,
        clock: Clock,
        lifetime: timedelta,
        history: PermissionHistoryService,
        registration: RegistrationService,
    ) -> None:
        self._registration = registration
        self._history = history
        self._storage = storage
        self._access = access
        self._hasher = hasher
        self._policy = policy
        self._clock = clock
        self._lifetime = lifetime

    async def invite(self, principal: Principal, terms: InvitationTerms) -> IssuedInvitation:
        await self._require_may_manage(principal, terms.account_role, terms.membership)
        if terms.membership is not None:
            await existing_project(self._storage.projects, terms.membership.project_id)
        existing = await self._storage.users.find_by_email(terms.email)
        # Only an unverified pending placeholder can be claimed by accepting (`claim_invited`).
        if existing is not None and (
            not existing.invited or existing.state is not AccountState.PENDING_VERIFICATION
        ):
            raise already_exists(
                ResourceKindName.ACCOUNT,
                "An account with this email exists. Add it to the project as a member instead.",
            )
        now = self._clock.now()
        await self._store_expiry_of_pending_invitation_for(terms.email, now)
        token = SecretToken.issue(TokenPurpose.INVITATION)
        invitation = Invitation(
            id=InvitationId.generate(),
            email=terms.email,
            account_role=terms.account_role,
            membership=terms.membership,
            stored_state=InvitationState.PENDING,
            invited_by=principal.user_id,
            invited_at=now,
            expires_at=now + self._lifetime,
            finished_at=None,
            accepted_user_id=None,
        )
        outcome = await self._storage.invitations.insert(invitation, token.digest())
        if outcome is InsertOutcome.DUPLICATE_KEY:
            raise already_exists(
                ResourceKindName.INVITATION,
                "A pending invitation for this email exists. Revoke it to invite again.",
            )
        return IssuedInvitation(invitation=invitation, acceptance_token=token)

    async def list_invitations(
        self, principal: Principal, project_id: ProjectId | None
    ) -> list[Invitation]:
        """The invitations into a project, or, for administrators, all of them."""
        if project_id is None:
            await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        else:
            await self._access.require(
                principal, Action.MANAGE_MEMBERS, ProjectResource(project_id)
            )
        return await self._storage.invitations.list_for(project_id)

    async def revoke(self, principal: Principal, invitation_id: InvitationId) -> Invitation:
        invitation = await self._existing_invitation(invitation_id)
        await self._require_may_manage(principal, invitation.account_role, invitation.membership)
        await self._transition(invitation, InvitationEvent.REVOKE, accepted_user_id=None)
        return await self._existing_invitation(invitation_id)

    async def accept(
        self, acceptance_token: SecretToken, *, password: Password, display_name: DisplayName
    ) -> AcceptedInvitation:
        self._policy.check(password)
        invitation = await self._storage.invitations.find_by_token_digest(acceptance_token.digest())
        if invitation is None:
            raise not_found(ResourceKindName.INVITATION, "No invitation has this token.")
        # Fail fast on a non-pending invitation before spending time on hashing.
        INVITATION_STATE_MACHINE.apply(
            invitation.observed_state(self._clock.now()), InvitationEvent.ACCEPT
        )
        password_hash = await self._hasher.hash(password)
        existing = await self._storage.users.find_by_email(invitation.email)
        placeholder = existing if existing is not None and existing.invited else None
        user_id = placeholder.id if placeholder is not None else UserId.generate()
        now = await self._transition(invitation, InvitationEvent.ACCEPT, accepted_user_id=user_id)
        user = User(
            id=user_id,
            email=invitation.email,
            display_name=display_name,
            account_role=invitation.account_role,
            state=AccountState.PENDING_VERIFICATION,
            created_at=now,
        )
        try:
            return await self._create_account(
                invitation, user, password_hash, now, claim=placeholder is not None
            )
        except DmwError:
            _logger.exception(
                "Invitation accepted, but its account was not created; invite again",
                extra=log_fields(invitation_id=str(invitation.id)),
            )
            raise

    async def _create_account(
        self,
        invitation: Invitation,
        user: User,
        password_hash: PasswordHash,
        now: datetime,
        *,
        claim: bool,
    ) -> AcceptedInvitation:
        """`claim` takes over the seed placeholder with `user.id` instead of inserting."""
        if claim:
            claimed = await self._storage.users.claim_invited(
                user.id,
                password_hash=password_hash,
                display_name=user.display_name,
                account_role=invitation.account_role,
            )
            if claimed is None:
                raise already_exists(
                    ResourceKindName.ACCOUNT, "The invited account was claimed meanwhile."
                )
            user = claimed
        else:
            outcome = await self._storage.users.insert(
                user, password_hash, first_administrator=False
            )
            if outcome is InsertOutcome.DUPLICATE_KEY:
                raise already_exists(ResourceKindName.ACCOUNT, "An account with this email exists.")
        await self._registration.account_registered(user)
        if invitation.membership is None:
            return AcceptedInvitation(user=user, membership=None)
        membership = Membership(
            project_id=invitation.membership.project_id,
            user_id=user.id,
            role=invitation.membership.role,
            added_by=invitation.invited_by,
            added_at=now,
        )
        await self._storage.memberships.insert(membership)
        await self._history.membership_granted(
            membership.project_id, user.id, membership.role, actor=invitation.invited_by
        )
        return AcceptedInvitation(user=user, membership=membership)

    async def _transition(
        self, invitation: Invitation, event: InvitationEvent, *, accepted_user_id: UserId | None
    ) -> datetime:
        """Apply `event` with one conditional write; return the time it was applied at."""
        now = self._clock.now()
        target = INVITATION_STATE_MACHINE.apply(invitation.observed_state(now), event)
        if await self._storage.invitations.finish_pending(
            invitation.id, target=target, now=now, accepted_user_id=accepted_user_id
        ):
            return now
        current = await self._existing_invitation(invitation.id)
        raise lost_transition_error(INVITATION_STATE_MACHINE, current.observed_state(now), event)

    async def _store_expiry_of_pending_invitation_for(
        self, email: EmailAddress, now: datetime
    ) -> None:
        """A stored-pending invitation past its expiry still holds the one-pending-per-email
        index. Store its expiry, so a new invitation can take its place."""
        pending = await self._storage.invitations.find_stored_pending_for(email)
        if pending is not None and pending.observed_state(now) is InvitationState.EXPIRED:
            await self._storage.invitations.finish_pending(
                pending.id, target=InvitationState.EXPIRED, now=now, accepted_user_id=None
            )

    async def _require_may_manage(
        self,
        principal: Principal,
        account_role: AccountRole,
        membership: InvitedMembership | None,
    ) -> None:
        """Administrators manage every invitation; project administrators manage member
        invitations into their own project. A membership always needs `manage_members` in
        its project, which nobody holds in the installation's core (ADR-0037 D5)."""
        if account_role is AccountRole.ADMINISTRATOR or membership is None:
            await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        if membership is not None:
            await self._access.require(
                principal, Action.MANAGE_MEMBERS, ProjectResource(membership.project_id)
            )

    async def _existing_invitation(self, invitation_id: InvitationId) -> Invitation:
        invitation = await self._storage.invitations.find_by_id(invitation_id)
        if invitation is None:
            raise not_found(ResourceKindName.INVITATION, "No invitation has this ID.")
        return invitation
