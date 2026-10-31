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
    from dmw.kernel.ids import UserId


@final
class AccountOnboarding:
    __slots__ = ("_approval", "_clock", "_installed", "_outbox", "_storage")

    def __init__(
        self,
        *,
        storage: AccountRecords,
        installed: InstalledSettings,
        clock: Clock,
        approval: SignUpApproval,
        outbox: EmailOutbox,
    ) -> None:
        self._storage = storage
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
        groups, added by `actor`, and its invitation's groups, added by whoever invited. Called
        before the state is written, and safe to call again: a group it is in already stays as
        it is, and a group removed since is skipped."""
        invitation = await self._storage.invitations.find_accepted_by(user.id)
        invited = invitation.group_ids if invitation is not None else frozenset()
        now = self._clock.now()
        for group in await self.groups_to_join(invitation):
            added_by = invitation.invited_by if invitation and group.id in invited else actor
            await self._storage.group_members.insert(
                GroupMember(group_id=group.id, user_id=user.id, added_by=added_by, added_at=now)
            )
