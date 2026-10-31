"""A new account's way to `active` (F133, built provisionally): whether it needs an
administrator's approval, what it waits for now, and what it gets once it is active.

An account administrator's invitation is the approval (PP-D1), so confirming the email is all
its owner still does. Once active for the first time, the account joins the installation's
default groups (`new_account_groups`, as Keycloak's and Atlassian's default groups) and the
groups its invitation named, as GitHub's organisation invitations name teams. Every way into
`active` for the first time comes through `activated`; enabling a disabled account doesn't.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.groups import GroupMember
from dmw.accounts.domain.users import account_wait
from dmw.kernel.config import SignUpApproval

if TYPE_CHECKING:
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

    async def needs_approval(self, user: User) -> bool:
        """The installation approves sign-ups, and no account administrator's invitation
        made this account (PP-D1)."""
        if self._approval is SignUpApproval.NONE:
            return False
        invitation = await self._storage.invitations.find_accepted_by(user.id)
        return invitation is None or not invitation.approves_account

    async def waits_for(self, user: User) -> AccountWait:
        """What the pending account waits for now (`account_wait`)."""
        return account_wait(
            user.state,
            mail_delivered=self._outbox.delivers,
            needs_approval=await self.needs_approval(user),
        )

    async def activated(self, user: User, *, actor: UserId) -> None:
        """The account just became active for the first time: it joins the default groups,
        added by `actor`, and its invitation's groups, added by whoever invited. A group
        removed since is skipped; a group it is in already stays as it is."""
        invitation = await self._storage.invitations.find_accepted_by(user.id)
        invited = invitation.group_ids if invitation is not None else frozenset()
        defaults = (await self._installed.current()).new_account_groups
        existing = await self._storage.groups.list_by_ids(defaults | invited)
        now = self._clock.now()
        for group in existing:
            added_by = invitation.invited_by if invitation and group.id in invited else actor
            await self._storage.group_members.insert(
                GroupMember(group_id=group.id, user_id=user.id, added_by=added_by, added_at=now)
            )
