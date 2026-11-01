"""Invitation-based sign-up (FR-ACCESS-1).

An administrator invites into the installation, optionally as an administrator; a project
administrator invites into their project. Either may name groups the person joins once
active (F133). The acceptance token goes back to the inviter (invitations send no mail).
Accepting creates the account and puts it into the project's starter group of the invited
role (permissions revision 3, GS-5). The
account must verify its email and pass the installation approval policy before
authenticating, except that an account administrator's invitation is the approval (PP-D1):
where the server delivers mail, confirming the email activates the account; where it
delivers none, accepting does, as the administrator handed the link over (PP-D2). Both are
built provisionally, awaiting acceptance.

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

from dmw.accounts.domain.access_views import offered_access
from dmw.accounts.domain.credentials import SecretToken, TokenPurpose
from dmw.accounts.domain.groups import check_invitation_groups, may_name_in_invitation
from dmw.accounts.domain.identifiers import InvitationId
from dmw.accounts.domain.invitations import (
    INVITATION_STATE_MACHINE,
    Invitation,
    InvitationEvent,
    InvitationOffer,
    InvitationPreview,
    InvitationState,
)
from dmw.accounts.domain.permission_sets import STARTER_GROUP_OF_ROLE, SystemGroup
from dmw.accounts.domain.permissions import (
    Action,
    InstallationResource,
    Principal,
    ProjectResource,
)
from dmw.accounts.domain.users import AccountEvent, AccountRole, AccountState, User
from dmw.accounts.persistence.ports.identity import AccountInsert
from dmw.accounts.services.permission_groups.guard import require_givable, require_rank
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    already_exists,
    apply_account_event,
    existing_project,
    lost_transition_error,
    not_found,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime, timedelta

    from dmw.accounts.domain.credentials import Password, PasswordHash, PasswordPolicy
    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.invitations import InvitationTerms, InvitedMembership
    from dmw.accounts.domain.values import DisplayName, EmailAddress
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock, PasswordHasher
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.onboarding import AccountOnboarding
    from dmw.accounts.services.permission_groups.starter import StarterGroups
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.permission_reader import PermissionReader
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
    membership: InvitedMembership | None
    """The project and role it invited into; the role's starter group is joined."""


@final
class InvitationService:
    __slots__ = (
        "_access",
        "_clock",
        "_hasher",
        "_history",
        "_lifetime",
        "_onboarding",
        "_policy",
        "_reader",
        "_registration",
        "_starter",
        "_storage",
    )

    def __init__(  # noqa: PLR0913 - collaborators are injected by keyword
        self,
        *,
        storage: AccountRecords,
        access: AccessControl,
        hasher: PasswordHasher,
        policy: PasswordPolicy,
        clock: Clock,
        lifetime: timedelta,
        history: PermissionHistoryService,
        registration: RegistrationService,
        onboarding: AccountOnboarding,
        reader: PermissionReader,
        starter: StarterGroups,
    ) -> None:
        self._reader = reader
        self._starter = starter
        self._onboarding = onboarding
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
        await self._require_may_give(principal, terms.account_role, terms.membership, terms.groups)
        by_account_administrator = await self._access.can(
            principal, Action.MANAGE_ACCOUNTS, InstallationResource()
        )
        if terms.groups:
            check_invitation_groups(
                terms.groups,
                {group.id: group for group in await self._storage.groups.list_by_ids(terms.groups)},
                project_id=terms.membership.project_id if terms.membership is not None else None,
                by_account_administrator=by_account_administrator,
            )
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
            group_ids=terms.groups,
            approves_account=by_account_administrator,
            stored_state=InvitationState.PENDING,
            invited_by=principal.user_id,
            invited_at=now,
            expires_at=now + self._lifetime,
            finished_at=None,
            accepted_user_id=None,
        )
        if not await self._storage.invitations.insert(invitation, token.digest()):
            raise already_exists(
                ResourceKindName.INVITATION,
                "A pending invitation for this email exists. Revoke it to invite again.",
            )
        return IssuedInvitation(invitation=invitation, acceptance_token=token)

    async def list_invitations(
        self, principal: Principal, project_id: ProjectId | None
    ) -> list[InvitationOffer]:
        """The invitations into a project, or, for administrators, all of them, each with
        what it offers."""
        if project_id is None:
            await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        else:
            await self._access.require(
                principal, Action.MANAGE_MEMBERS, ProjectResource(project_id)
            )
        return await self._offers(await self._storage.invitations.list_for(project_id))

    async def offerable_groups(
        self, principal: Principal, project_id: ProjectId | None
    ) -> list[Group]:
        """The groups `principal` may name in an invitation, into `project_id` or into no
        project: what the invitation forms offer (`may_name_in_invitation`)."""
        if project_id is None:
            await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        else:
            await self._access.require(
                principal, Action.MANAGE_MEMBERS, ProjectResource(project_id)
            )
        by_account_administrator = await self._access.can(
            principal, Action.MANAGE_ACCOUNTS, InstallationResource()
        )
        candidates = (
            await self._storage.groups.list_installation_groups()
            if by_account_administrator
            else []
        )
        if project_id is not None:
            candidates += await self._storage.groups.list_project_groups(project_id)
        return [
            group
            for group in candidates
            if may_name_in_invitation(
                group, project_id=project_id, by_account_administrator=by_account_administrator
            )
        ]

    async def preview(self, acceptance_token: SecretToken) -> InvitationPreview | InvitationState:
        """What the invitation with this token offers, for its holder before accepting: the
        token is the proof that it was handed to them. A finished one (accepted, revoked,
        expired) tells its holder only that: its state, nothing it offered."""
        invitation = await self._storage.invitations.find_by_token_digest(acceptance_token.digest())
        if invitation is None:
            raise not_found(ResourceKindName.INVITATION, "No invitation has this token.")
        state = invitation.observed_state(self._clock.now())
        if state is not InvitationState.PENDING:
            return state
        (offer,) = await self._offers([invitation])
        joins = await self._onboarding.groups_to_join(invitation)
        membership = invitation.membership
        holding = None
        groups = await self._reader.whole()
        if membership is not None:
            starter = groups.system_group(
                STARTER_GROUP_OF_ROLE[membership.role], membership.project_id
            )
            joined = [group.id for group in joins] + ([starter] if starter is not None else [])
            holding = offered_access(groups, membership.project_id, joined, UserId.generate())
        names = {} if holding is None else {g: groups.groups[g].name.text for g in holding.groups}
        return InvitationPreview(
            offer=offer,
            holding=holding,
            joins=tuple(sorted(group.name.text for group in joins)),
            names=names,
        )

    async def offers_accepted_by(
        self, principal: Principal, user_ids: Iterable[UserId]
    ) -> dict[UserId, InvitationOffer]:
        """For administrators: the invitation each of these accounts came from, if any, so
        the pending accounts say who invited whom into what."""
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        accepted = [
            invitation
            for user_id in user_ids
            if (invitation := await self._storage.invitations.find_accepted_by(user_id))
        ]
        return {
            offer.invitation.accepted_user_id: offer
            for offer in await self._offers(accepted)
            if offer.invitation.accepted_user_id is not None
        }

    async def _offers(self, invitations: list[Invitation]) -> list[InvitationOffer]:
        """The invitations with the names of their inviters, projects and groups."""
        inviters = await self._storage.users.find_by_ids(
            invitation.invited_by for invitation in invitations
        )
        projects = {
            project.id: project
            for project in await self._storage.projects.list_by_ids(
                {inv.membership.project_id for inv in invitations if inv.membership is not None}
            )
        }
        groups = {
            group.id: group
            for group in await self._storage.groups.list_by_ids(
                {group_id for invitation in invitations for group_id in invitation.group_ids}
            )
        }
        return [
            InvitationOffer(
                invitation=invitation,
                invited_by=str(inviter.display_name)
                if (inviter := inviters.get(invitation.invited_by)) is not None
                else "",
                project_name=str(project.name)
                if invitation.membership is not None
                and (project := projects.get(invitation.membership.project_id)) is not None
                else None,
                group_names=tuple(
                    sorted(
                        groups[group_id].name.text
                        for group_id in invitation.group_ids
                        if group_id in groups
                    )
                ),
                needs_approval=self._onboarding.invitation_needs_approval(invitation),
            )
            for invitation in invitations
        ]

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
        await self._require_inviter_may_still_give(invitation)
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
            accepted = await self._create_account(
                invitation, user, password_hash, claim=placeholder is not None
            )
        except DmwError:
            _logger.exception(
                "Invitation accepted, but its account was not created; invite again",
                extra=log_fields(invitation_id=str(invitation.id)),
            )
            raise
        if invitation.approves_account and not self._registration.status().email_delivery:
            return AcceptedInvitation(
                user=await self._activate_unverified(accepted.user, invitation),
                membership=accepted.membership,
            )
        return accepted

    async def _activate_unverified(self, user: User, invitation: Invitation) -> User:
        """An administrator's invitation where the server delivers no mail: nobody can confirm
        the email, and the administrator vouches for the address they handed the link to, as
        `approve_unverified` lets them (PP-D2). Its groups first: a failure leaves it waiting
        for an administrator, whose approval completes it."""
        await self._onboarding.join_groups(user, actor=invitation.invited_by)
        active = await apply_account_event(
            self._storage.users, user, AccountEvent.APPROVE_UNVERIFIED
        )
        await self._history.account_changed(active, user.state, actor=invitation.invited_by)
        return active

    async def _create_account(
        self,
        invitation: Invitation,
        user: User,
        password_hash: PasswordHash,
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
            if outcome is not AccountInsert.INSERTED:
                raise already_exists(ResourceKindName.ACCOUNT, "An account with this email exists.")
        await self._registration.account_registered(user)
        # Its groups at once, checked a moment ago with the inviter's rights (GS-7).
        await self._onboarding.join_invited(user, invitation)
        membership = invitation.membership
        if membership is not None:
            # The role of an invitation is its project's starter group of that role (GS-5).
            await self._starter.join(
                membership.project_id,
                STARTER_GROUP_OF_ROLE[membership.role],
                user.id,
                actor=invitation.invited_by,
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

    async def _require_may_give(
        self,
        principal: Principal,
        account_role: AccountRole,
        membership: InvitedMembership | None,
        group_ids: Iterable[GroupId],
    ) -> None:
        """Inviting puts the person into groups: the named ones, the starter group of the
        invited role, and for an administrator the installation's Administrators. That needs
        managing each and being allowed to give what they give, as putting a person in does
        (GS-3, GS-4); checked when sent and again when accepted (GS-7)."""
        state = await self._reader.whole()
        targets = [group_id for group_id in group_ids if group_id in state.groups]
        if membership is not None:
            starter = state.system_group(
                STARTER_GROUP_OF_ROLE[membership.role], membership.project_id
            )
            targets += [starter] if starter is not None else []
        if account_role is AccountRole.ADMINISTRATOR:
            administrators = state.system_group(SystemGroup.ADMINISTRATORS)
            targets += [administrators] if administrators is not None else []
        newcomer = UserId.generate()
        joined = state
        for group_id in targets:
            require_rank(state, principal, group_id, project_id=state.groups[group_id].project_id)
            joined = joined.with_member(group_id, newcomer)
        require_givable(state, joined, (newcomer,), principal, joining=True)

    async def _require_inviter_may_still_give(self, invitation: Invitation) -> None:
        """Accepting gives what the groups give now, so the inviter must still be active and
        allowed to give it; otherwise they send a new invitation (GS-7)."""
        inviter = await self._storage.users.find_by_id(invitation.invited_by)
        if inviter is None or inviter.state is not AccountState.ACTIVE:
            raise _inviter_may_no_longer_give()
        inviting = Principal(user_id=inviter.id, account_role=inviter.account_role)
        try:
            await self._require_may_manage(inviting, invitation.account_role, invitation.membership)
            await self._require_may_give(
                inviting, invitation.account_role, invitation.membership, invitation.group_ids
            )
        except DmwError as error:
            if error.code is not ErrorCode.PERMISSION_DENIED:
                raise
            raise _inviter_may_no_longer_give() from error

    async def _existing_invitation(self, invitation_id: InvitationId) -> Invitation:
        invitation = await self._storage.invitations.find_by_id(invitation_id)
        if invitation is None:
            raise not_found(ResourceKindName.INVITATION, "No invitation has this ID.")
        return invitation


def _inviter_may_no_longer_give() -> DmwError:
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        "Whoever invited you may no longer give what this invitation offers. Ask them for a new "
        "invitation.",
        details={"reason": "inviter_authority"},
    )
