"""`InvitationAuthority`: who may invite whom into what (FR-ACCESS-1; permissions revision 3,
GS-3, GS-4 and GS-7). Administrators manage every invitation; whoever manages a project's people
invites into that project. An invitation puts the person into groups, so it passes the same
rank and grant checks as putting a person in, when it is sent and again when it is accepted."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.group_management import ungivable
from dmw.accounts.domain.permission_sets import STARTER_GROUP_OF_ROLE, SystemGroup
from dmw.accounts.domain.permissions import Action, InstallationResource, Principal, ProjectResource
from dmw.accounts.domain.users import AccountRole, AccountState
from dmw.accounts.services.permission_groups.guard import (
    is_administrator,
    require_givable,
    require_rank,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.invitations import Invitation, InvitedMembership
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_reader import PermissionReader


@final
class InvitationAuthority:
    __slots__ = ("_access", "_reader", "_storage")

    def __init__(
        self, *, storage: AccountRecords, reader: PermissionReader, access: AccessControl
    ) -> None:
        self._storage = storage
        self._reader = reader
        self._access = access

    async def require_may_manage(
        self,
        principal: Principal,
        account_role: AccountRole,
        membership: InvitedMembership | None,
        group_ids: Iterable[GroupId],
    ) -> None:
        """Inviting into a project needs managing its people (`manage_members`, which nobody
        holds in DMW's own project, ADR-0037 D5); inviting an administrator, into no project,
        or into an installation group needs managing accounts (GS-7)."""
        named = list(group_ids)
        installation = any(
            group.project_id is None for group in await self._storage.groups.list_by_ids(named)
        )
        if account_role is AccountRole.ADMINISTRATOR or membership is None or installation:
            await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        if membership is not None:
            await self._access.require(
                principal, Action.MANAGE_MEMBERS, ProjectResource(membership.project_id)
            )

    async def may_revoke(self, principal: Principal, invitation: Invitation) -> bool:
        """Whether revoking the invitation passes `require_may_manage`, for the lists that offer
        it: one that also carries an installation group needs managing accounts (GS-7)."""
        try:
            await self.require_may_manage(
                principal, invitation.account_role, invitation.membership, invitation.group_ids
            )
        except DmwError as error:
            if error.code is not ErrorCode.PERMISSION_DENIED:
                raise
            return False
        return True

    async def require_may_give(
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
        if membership is not None and membership.role is not None:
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

    async def require_inviter_may_still_give(self, invitation: Invitation) -> None:
        """Accepting gives what the groups give now, so the inviter must still be active and
        allowed to give it; otherwise they send a new invitation (GS-7)."""
        inviter = await self._storage.users.find_by_id(invitation.invited_by)
        if inviter is None or inviter.state is not AccountState.ACTIVE:
            raise _inviter_may_no_longer_give()
        inviting = Principal(user_id=inviter.id, account_role=inviter.account_role)
        try:
            await self.require_may_manage(
                inviting, invitation.account_role, invitation.membership, invitation.group_ids
            )
            await self.require_may_give(
                inviting, invitation.account_role, invitation.membership, invitation.group_ids
            )
        except DmwError as error:
            if error.code is not ErrorCode.PERMISSION_DENIED:
                raise
            raise _inviter_may_no_longer_give() from error


def gives_only_givable(state: PermissionState, principal: Principal, group_id: GroupId) -> bool:
    """Whether putting a newcomer into the group gives only what `principal` may give (GS-4),
    as `require_may_give` checks an invitation into it: for the lists that offer groups, so they
    offer none that sending would refuse."""
    newcomer = UserId.generate()
    joined = state.with_member(group_id, newcomer)
    missing = ungivable(
        state,
        joined,
        (newcomer,),
        actor=principal.user_id,
        administrator=is_administrator(principal),
        joining=True,
    )
    return not missing


def _inviter_may_no_longer_give() -> DmwError:
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        "Whoever invited you may no longer give what this invitation offers. Ask them for a new "
        "invitation.",
        details={"reason": "inviter_authority"},
    )
