"""What everyone holds in one project, read once from its records (F133): the one effective
read of roles and curation that the people list and every kind-curator reader share, so none
of them forgets the roles and curation groups give."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.accounts.domain.groups import with_inner_groups
from dmw.accounts.domain.project_access import project_holdings

if TYPE_CHECKING:
    from dmw.accounts.domain.project_access import PersonHolding
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.kernel.ids import ProjectId


async def holdings_in(storage: AccountRecords, project_id: ProjectId) -> list[PersonHolding]:
    """Everyone with a role in the project, own or through a group, with what they curate."""
    grants = await storage.group_grants.list_for_project(project_id)
    curations = await storage.group_curations.list_for_project(project_id)
    groups = {
        group.id: group
        for group in (
            *await storage.groups.list_installation_groups(),
            *await storage.groups.list_project_groups(project_id),
        )
    }
    giving = [grant.group_id for grant in grants] + [cur.group_id for cur in curations]
    return project_holdings(
        memberships=await storage.memberships.list_for_project(project_id),
        grants=grants,
        curations=curations,
        groups=groups,
        group_members=await storage.group_members.list_for(with_inner_groups(giving, groups)),
        assignments=await storage.curator_assignments.list_for(project_id),
    )
