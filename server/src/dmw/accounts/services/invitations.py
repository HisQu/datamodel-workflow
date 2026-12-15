"""Invitation-based sign-up (FR-ACCESS-1).

An invitation carries groups, a project's or the installation's, and whoever may manage them
may send it (GS-7). The acceptance token goes back to the inviter (invitations send no mail).
Accepting creates the account and puts it into the groups at once; one from before groups
carried them joins its role's starter group (GS-5). No invited account waits for an
administrator (PD-1): where the server delivers mail, confirming the email activates the
account; where it delivers none, accepting does, as the inviter handed the link over (PP-D2).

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
from dmw.accounts.domain.group_management import may_manage_group
from dmw.accounts.domain.identifiers import InvitationId
from dmw.accounts.domain.invitations import (
    INVITATION_STATE_MACHINE,
    Invitation,
    InvitationEvent,
    InvitationOffer,
    InvitationPreview,
    InvitationState,
    InvitedMembership,
)
from dmw.accounts.domain.permission_sets import STARTER_GROUP_OF_ROLE, SystemGroup
from dmw.accounts.domain.permissions import (
    Action,
    InstallationResource,
    Principal,
    ProjectResource,
)
from dmw.accounts.domain.users import AccountEvent, AccountRole, AccountState, User
from dmw.accounts.domain.values import invalid_value
from dmw.accounts.persistence.ports.identity import AccountInsert
from dmw.accounts.services.invitation_authority import InvitationAuthority, gives_only_givable
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    already_exists,
    apply_account_event,
    existing_project,
    lost_transition_error,
    not_found,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime, timedelta

    from dmw.accounts.domain.credentials import Password, PasswordHash, PasswordPolicy
    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.invitations import InvitationTerms
    from dmw.accounts.domain.values import DisplayName, EmailAddress
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock, PasswordHasher
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.account_capacity import AccountCapacity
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
        "_authority",
        "_capacity",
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
        capacity: AccountCapacity,
    ) -> None:
        self._capacity = capacity
        self._reader = reader
        self._authority = InvitationAuthority(storage=storage, reader=reader, access=access)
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
        """An invitation carrying groups (GS-7): a project's group carries its project, and an
        invitation carries one project at most. Accepting joins them; nobody approves."""
        membership = await self._carried_project(terms.groups)
        await self._authority.require_may_manage(
            principal, terms.account_role, membership, terms.groups
        )
        if membership is not None:
            await existing_project(self._storage.projects, membership.project_id)
        await self._authority.require_may_give(
            principal, terms.account_role, membership, terms.groups
        )
        existing = await self._storage.users.find_by_email(terms.email)
        if existing is None:
            await self._capacity.require_new_account(principal)
        # Only an unverified pending placeholder can be claimed by accepting (`claim_invited`).
        elif not existing.invited or existing.state is not AccountState.PENDING_VERIFICATION:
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
            membership=membership,
            group_ids=terms.groups,
            approves_account=True,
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
        """The groups `principal` may carry in an invitation (GS-7): the installation's groups for
        whoever manages accounts, the project's own for whoever manages its people, each only
        where its rank lets them manage it and they may give what it gives (GS-4), as sending
        checks. Not Everyone, which is every account, nor the Administrators, which the
        account role chooses."""
        if project_id is None:
            await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        else:
            await self._access.require(
                principal, Action.MANAGE_MEMBERS, ProjectResource(project_id)
            )
        manages_accounts = await self._access.can(
            principal, Action.MANAGE_ACCOUNTS, InstallationResource()
        )
        state = await self._reader.whole()
        candidates = [
            group
            for group in state.groups.values()
            if (group.project_id is None and manages_accounts)
            or (project_id is not None and group.project_id == project_id)
        ]
        administrator = principal.account_role is AccountRole.ADMINISTRATOR
        return sorted(
            (
                group
                for group in candidates
                if (record := state.permissions.get(group.id)) is not None
                and record.system not in {SystemGroup.ADMINISTRATORS, SystemGroup.EVERYONE}
                and may_manage_group(
                    state,
                    group.id,
                    project_id=group.project_id,
                    actor=principal.user_id,
                    administrator=administrator,
                )
                and gives_only_givable(state, principal, group.id)
            ),
            key=lambda group: group.name.key,
        )

    async def givers(self, principal: Principal, project_id: ProjectId) -> list[str]:
        """Who else may add people to one of the project's groups, by name: what Add people says
        to someone who may give none of them (`offerable_groups`; walk 6, 17 Nov). Needs
        `manage_members`, as `offerable_groups` does."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        return await self._access.project_givers(project_id, viewer=principal.user_id)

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
        starter = await self._carried_groups(invitation) - invitation.group_ids
        joins = [
            *await self._onboarding.groups_to_join(invitation),
            *(await self._storage.groups.list_by_ids(starter) if starter else []),
        ]
        membership = invitation.membership
        holding = None
        groups = await self._reader.whole()
        if membership is not None:
            joined = [group.id for group in joins]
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

    async def _carried_groups(self, invitation: Invitation) -> frozenset[GroupId]:
        """The groups accepting joins (GS-7): those it names and, for an invitation made before
        groups carried them, its role's starter group (GS-5)."""
        membership = invitation.membership
        if membership is None or membership.role is None:
            return invitation.group_ids
        starter = await self._starter.group_of(
            membership.project_id, STARTER_GROUP_OF_ROLE[membership.role]
        )
        return invitation.group_ids | ({starter} if starter is not None else frozenset())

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
        carried = {
            invitation.id: await self._carried_groups(invitation) for invitation in invitations
        }
        groups = {
            group.id: group
            for group in await self._storage.groups.list_by_ids(
                {group_id for group_ids in carried.values() for group_id in group_ids}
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
                        for group_id in carried[invitation.id]
                        if group_id in groups
                    )
                ),
            )
            for invitation in invitations
        ]

    async def revoke(self, principal: Principal, invitation_id: InvitationId) -> Invitation:
        invitation = await self._existing_invitation(invitation_id)
        await self._authority.require_may_manage(
            principal, invitation.account_role, invitation.membership, invitation.group_ids
        )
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
        await self._authority.require_inviter_may_still_give(invitation)
        password_hash = await self._hasher.hash(password)
        existing = await self._storage.users.find_by_email(invitation.email)
        placeholder = existing if existing is not None and existing.invited else None
        if placeholder is None:
            await self._capacity.require_account_slot()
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
        # No mail: the inviter vouches for the address they handed the link to (PP-D2).
        if not self._registration.email_delivery:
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
        if membership is not None and membership.role is not None:
            # An invitation from before groups carried them: its role's starter group (GS-5).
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

    async def _carried_project(self, group_ids: frozenset[GroupId]) -> InvitedMembership | None:
        """The project the carried groups belong to; None for installation groups only."""
        groups = await self._storage.groups.list_by_ids(group_ids)
        if len(groups) != len(group_ids):
            raise not_found(ResourceKindName.GROUP, "No group has this ID.")
        projects = {group.project_id for group in groups if group.project_id is not None}
        if len(projects) > 1:
            raise invalid_value(
                field="groups",
                rule="one_project",
                message="An invitation carries the groups of one project at most.",
            )
        return InvitedMembership(projects.pop()) if projects else None

    async def _existing_invitation(self, invitation_id: InvitationId) -> Invitation:
        invitation = await self._storage.invitations.find_by_id(invitation_id)
        if invitation is None:
            raise not_found(ResourceKindName.INVITATION, "No invitation has this ID.")
        return invitation
