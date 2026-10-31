"""What everyone holds in one project, read once from its records (F133): the one effective
read of roles and curation that the people list, every kind-curator reader and an invitation's
preview share, so none of them forgets the roles and curation groups give."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.accounts.domain.groups import GroupMember, with_inner_groups
from dmw.accounts.domain.project_access import project_holdings
from dmw.accounts.domain.projects import Membership
from dmw.kernel.ids import UserId

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime

    from dmw.accounts.domain.groups import Group, GroupCuration, GroupGrant
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.project_access import PersonHolding
    from dmw.accounts.domain.projects import ProjectRole
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.kernel.ids import ProjectId


async def holdings_in(storage: AccountRecords, project_id: ProjectId) -> list[PersonHolding]:
    """Everyone with a role in the project, own or through a group, with what they curate."""
    grants, curations, groups = await _what_groups_give(storage, project_id)
    giving = [grant.group_id for grant in grants] + [cur.group_id for cur in curations]
    return project_holdings(
        memberships=await storage.memberships.list_for_project(project_id),
        grants=grants,
        curations=curations,
        groups=groups,
        group_members=await storage.group_members.list_for(with_inner_groups(giving, groups)),
        assignments=await storage.curator_assignments.list_for(project_id),
    )


async def holding_offered(
    storage: AccountRecords,
    project_id: ProjectId,
    *,
    role: ProjectRole,
    group_ids: Iterable[GroupId],
    at: datetime,
) -> PersonHolding:
    """What an account not made yet would hold in the project with its own role there and
    these groups: an invitation's offer (F133), by the same fold as everyone's holdings."""
    grants, curations, groups = await _what_groups_give(storage, project_id)
    newcomer = UserId.generate()
    (holding,) = project_holdings(
        memberships=[
            Membership(
                project_id=project_id, user_id=newcomer, role=role, added_by=newcomer, added_at=at
            )
        ],
        grants=grants,
        curations=curations,
        groups=groups,
        group_members=[
            GroupMember(group_id=group_id, user_id=newcomer, added_by=newcomer, added_at=at)
            for group_id in group_ids
        ],
        assignments=(),
    )
    return holding


async def _what_groups_give(
    storage: AccountRecords, project_id: ProjectId
) -> tuple[list[GroupGrant], list[GroupCuration], dict[GroupId, Group]]:
    """The project's group roles and curation, and the groups that may hold them."""
    grants = await storage.group_grants.list_for_project(project_id)
    curations = await storage.group_curations.list_for_project(project_id)
    groups = {
        group.id: group
        for group in (
            *await storage.groups.list_installation_groups(),
            *await storage.groups.list_project_groups(project_id),
        )
    }
    return grants, curations, groups
