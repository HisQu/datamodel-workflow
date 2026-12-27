"""`InvitationOffers`: what stored invitations offer, in the names a person reads (F133, GS-7), for
the lists of them, their link's preview and the accounts they made. It decides nothing about who
may read one: `InvitationService` checks that first."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.invitations import Invitation, InvitationOffer
from dmw.accounts.domain.permission_sets import STARTER_GROUP_OF_ROLE

if TYPE_CHECKING:
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.services.permission_groups.starter import StarterGroups


@final
class InvitationOffers:
    __slots__ = ("_starter", "_storage")

    def __init__(self, *, storage: AccountRecords, starter: StarterGroups) -> None:
        self._storage = storage
        self._starter = starter

    async def carried_groups(self, invitation: Invitation) -> frozenset[GroupId]:
        """The groups accepting joins (GS-7): those it names and, for an invitation made before
        groups carried them, its role's starter group (GS-5)."""
        membership = invitation.membership
        if membership is None or membership.role is None:
            return invitation.group_ids
        starter = await self._starter.group_of(
            membership.project_id, STARTER_GROUP_OF_ROLE[membership.role]
        )
        return invitation.group_ids | ({starter} if starter is not None else frozenset())

    async def of(self, invitations: list[Invitation]) -> list[InvitationOffer]:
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
            invitation.id: await self.carried_groups(invitation) for invitation in invitations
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
