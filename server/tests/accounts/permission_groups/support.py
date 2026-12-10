"""What the group services' tests share: a check's answer, the code of a refusal, and a lower
manager's group. A project's starter group is `tests.accounts.support.project_group`."""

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
    from dmw.kernel.errors import ErrorCode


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
    """A project group right below Administrators, with View, See others' Runs, Propose and
    Manage people: what the starter groups below it give, so its members may give them."""
    leads = await accounts.groups.create(
        admin,
        GroupName("Fictional leads"),
        project_id=project.id,
        parent_id=None,
        grants=grants_of(
            Permission.VIEW,
            Permission.SEE_OTHERS_RUNS,
            Permission.PROPOSE,
            Permission.MANAGE_PEOPLE,
        ),
    )
    await accounts.group_members.add_member(admin, leads.id, lead.id)
    view = await accounts.access_lists.project_list(admin, project.id)
    order = [group.group.id for group in view.access.groups]
    order.remove(leads.id)
    order.insert(1, leads.id)
    await accounts.group_lists.reorder(admin, project.id, order, revision=view.access.revision)
    return leads.id
