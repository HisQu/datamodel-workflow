"""A whole item kind is curated through a group's Curate grant (permissions revision 3, GS-1 and
GS-2; F133: "get people to be able to be curator"): everyone the group reaches, in it and in the
groups inside it, reviews that kind where the group applies and they may view; a review keeps
what let its reviewer decide (Q-67); and every reader of kind curators agrees with the
permission check. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import GroupName, ItemKindName, Permission
from dmw.accounts.domain.groups import GroupCurationReference
from dmw.accounts.domain.permission_sets import Grant, grants_of
from dmw.accounts.domain.permissions import Action, ItemResource
from dmw.kernel.ids import ItemId
from tests.accounts.support import (
    create_project,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule

TOOL = ItemKindName("tool")
STEP = ItemKindName("step")


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_groups_curate_reaches_everyone_in_it_and_in_the_groups_inside(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional register")
    curating_tools = frozenset({Grant(Permission.CURATE, TOOL)})
    staff = await accounts.groups.create(
        admin,
        GroupName("Fictional staff"),
        project_id=None,
        parent_id=None,
        grants=curating_tools,
    )
    editors = await accounts.groups.create(
        admin,
        GroupName("Fictional editors"),
        project_id=None,
        parent_id=staff.id,
        grants=frozenset(),
    )
    eda = await invite_and_accept(accounts, administrator, "eda.editor")
    await accounts.group_members.add_member(admin, editors.id, eda.id)
    await accounts.group_lists.include(admin, project.id, staff.id, {}, reason=None)
    tool = ItemResource(project_id=project.id, item_kind=TOOL, item_id=ItemId.generate())
    step = ItemResource(project_id=project.id, item_kind=STEP, item_id=ItemId.generate())

    # Curate counts only for someone who may view the project (GS-2).
    assert not await accounts.access.can(principal_of(eda), Action.REVIEW_CHANGE, tool)
    assert eda.id not in (await accounts.curators.kind_curators(project.id)).get("tool", ())

    await accounts.groups.set_grants(
        admin, staff.id, grants_of(Permission.VIEW) | curating_tools, reason=None
    )

    assert await accounts.access.can(principal_of(eda), Action.REVIEW_CHANGE, tool)
    assert not await accounts.access.can(principal_of(eda), Action.REVIEW_CHANGE, step)
    # Every reader of kind curators (the process graph, source pushes) agrees with `can`.
    assert eda.id in (await accounts.curators.kind_curators(project.id))["tool"]
    grants = await accounts.access.covering_grants(principal_of(eda), tool)
    assert grants == (GroupCurationReference(group_id=staff.id, item_kind=TOOL),)
    assert str(grants[0]) == f"group:{staff.id}:tool"

    await accounts.groups.set_grants(admin, staff.id, grants_of(Permission.VIEW), reason=None)

    assert not await accounts.access.can(principal_of(eda), Action.REVIEW_CHANGE, tool)
    assert eda.id not in (await accounts.curators.kind_curators(project.id)).get("tool", ())
    assert await accounts.access.covering_grants(principal_of(eda), tool) == ()
