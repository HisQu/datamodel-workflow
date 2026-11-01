"""A new account's way to `active` (F133, built provisionally): whether it needs an
administrator's approval, what it waits for now, and what it gets once it is active.

An account administrator's invitation is the approval (PP-D1), so confirming the email is all
its owner still does. On becoming active for the first time, the account joins the
installation's default groups (`new_account_groups`, as Keycloak's and Atlassian's default
groups) and the groups its invitation named, as GitHub's organisation invitations name teams.
Every way into `active` for the first time calls `join_groups` before it writes the state, so
a failure leaves the account pending and the same way in completes it; enabling a disabled
account doesn't call it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.groups import GroupMember
from dmw.accounts.domain.permission_history import GroupChangeRecord, PermissionChange
from dmw.accounts.domain.permission_mapping import MIGRATION_NAME
from dmw.accounts.domain.users import PENDING_ACCOUNT_STATES, account_wait
from dmw.kernel.config import SignUpApproval

if TYPE_CHECKING:
    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.invitations import Invitation
    from dmw.accounts.domain.users import AccountWait, User
    from dmw.accounts.email.outbox import EmailOutbox
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.kernel.ids import UserId


@final
class AccountOnboarding:
    __slots__ = ("_approval", "_clock", "_history", "_installed", "_outbox", "_storage")

    def __init__(  # noqa: PLR0913 - the module's services, by keyword
        self,
        *,
        storage: AccountRecords,
        installed: InstalledSettings,
        clock: Clock,
        approval: SignUpApproval,
        outbox: EmailOutbox,
        history: PermissionHistoryService,
    ) -> None:
        self._storage = storage
        self._history = history
        self._installed = installed
        self._clock = clock
        self._approval = approval
        self._outbox = outbox

    def invitation_needs_approval(self, invitation: Invitation) -> bool:
        """Whether the account an invitation makes waits for an administrator: the
        installation approves sign-ups, and no account administrator issued it (PP-D1)."""
        return self._approval is SignUpApproval.REQUIRED and not invitation.approves_account

    async def needs_approval(self, user: User) -> bool:
        """`invitation_needs_approval` for the invitation that made the account; without one,
        the installation's policy for sign-ups."""
        invitation = await self._storage.invitations.find_accepted_by(user.id)
        if invitation is None:
            return self._approval is SignUpApproval.REQUIRED
        return self.invitation_needs_approval(invitation)

    async def waits_for(self, user: User) -> AccountWait:
        """What the pending account waits for now (`account_wait`)."""
        return account_wait(
            user.state,
            mail_delivered=self._outbox.delivers,
            needs_approval=await self.needs_approval(user),
        )

    async def wait_of(self, user: User) -> AccountWait | None:
        """What any account waits for, wherever accounts are listed: `waits_for` for a pending
        one; None for the others, which wait for nothing."""
        return await self.waits_for(user) if user.state in PENDING_ACCOUNT_STATES else None

    async def groups_to_join(self, invitation: Invitation | None) -> list[Group]:
        """The groups an account joins once active: the installation's default groups and
        those its invitation names, as they exist now."""
        invited = invitation.group_ids if invitation is not None else frozenset()
        defaults = (await self._installed.current()).new_account_groups
        return await self._storage.groups.list_by_ids(defaults | invited)

    async def join_groups(self, user: User, *, actor: UserId) -> None:
        """The account is about to become active for the first time: it joins the default
        groups, added by `actor`. Its invitation's groups were joined at acceptance (GS-7), so
        a removal since stands; only an invitation accepted before the move to groups as
        permission sets still brings its groups now. Called before the state is written, and
        safe to call again: a group it is in already stays as it is."""
        invitation = await self._storage.invitations.find_accepted_by(user.id)
        moved = await self._storage.permission_migrations.applied_at(MIGRATION_NAME)
        accepted_before_the_move = (
            invitation is not None
            and invitation.finished_at is not None
            and (moved is None or invitation.finished_at < moved)
        )
        invited = invitation.group_ids if invitation and accepted_before_the_move else frozenset()
        defaults = (await self._installed.current()).new_account_groups
        for group in await self._storage.groups.list_by_ids(defaults | invited):
            added_by = invitation.invited_by if invitation and group.id in invited else actor
            await self._join(group, user, added_by)

    async def join_invited(self, user: User, invitation: Invitation) -> None:
        """Accepting an invitation: its groups at once, added by whoever invited (GS-7)."""
        for group in await self._storage.groups.list_by_ids(invitation.group_ids):
            await self._join(group, user, invitation.invited_by)

    async def _join(self, group: Group, user: User, added_by: UserId) -> None:
        member = GroupMember(
            group_id=group.id, user_id=user.id, added_by=added_by, added_at=self._clock.now()
        )
        if await self._storage.group_members.insert(member):
            await self._history.group_recorded(
                group.project_id,
                PermissionChange.GROUP_MEMBER_ADDED,
                GroupChangeRecord(group_id=group.id, group_name=group.name.text),
                actor=added_by,
                user_id=user.id,
            )
