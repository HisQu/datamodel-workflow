"""What the group services' tests share: a project's starter group, a check's answer, the
code of a refusal, and a lower manager's group."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import GroupName, ProjectResource
from dmw.accounts.domain.permission_sets import Permission, grants_of
from dmw.kernel.errors import DmwError
from tests.accounts.support import principal_of

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from dmw.accounts import AccountsModule, Action, Principal, Project, User
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_sets import SystemGroup
    from dmw.kernel.errors import ErrorCode
    from dmw.kernel.ids import ProjectId


async def starter(
    accounts: AccountsModule, viewer: Principal, project_id: ProjectId, system: SystemGroup
) -> GroupId:
    view = await accounts.access_lists.project_list(viewer, project_id)
    return next(group.group.id for group in view.access.groups if group.system is system)


async def may(accounts: AccountsModule, user: User, action: Action, project: Project) -> bool:
    return await accounts.access.can(principal_of(user), action, ProjectResource(project.id))


async def refusal_code(call: Awaitable[object]) -> ErrorCode:
    """The code of the error the call raises."""
    with pytest.raises(DmwError) as raised:
        await call
    return raised.value.code


async def leads(
    accounts: AccountsModule, admin: Principal, project: Project, lead: User
) -> GroupId:
    """A project group right below Administrators, with View, Propose and Manage people."""
    leads = await accounts.groups.create(
        admin,
        GroupName("Fictional leads"),
        project_id=project.id,
        parent_id=None,
        grants=grants_of(Permission.VIEW, Permission.PROPOSE, Permission.MANAGE_PEOPLE),
    )
    await accounts.group_members.add_member(admin, leads.id, lead.id)
    view = await accounts.access_lists.project_list(admin, project.id)
    order = [group.group.id for group in view.access.groups]
    order.remove(leads.id)
    order.insert(1, leads.id)
    await accounts.group_lists.reorder(admin, project.id, order, revision=view.access.revision)
    return leads.id
