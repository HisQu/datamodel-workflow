"""Projects, the people in their groups and their item curators: the stored side of
FR-ACCESS-3 (people join a project through its groups, permissions revision 3)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    Action,
    CurationScope,
    GroupName,
    ItemKindName,
    ItemResource,
    Permission,
    ProjectResource,
    SystemGroup,
)
from dmw.accounts.domain.permission_sets import grants_of
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from tests.accounts.support import (
    create_project,
    invite_and_accept,
    join_project_group,
    principal_of,
    project_group,
    set_up_administrator,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_the_last_project_administrator_may_leave_once_another_has_joined(
    accounts: AccountsModule,
) -> None:
    """GS-3: each project's Administrators keep a direct active member."""
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional chronicles")
    lea = await invite_and_accept(accounts, administrator, "lea.reader", project=project)
    acting = principal_of(administrator)
    administrators = await project_group(
        accounts, administrator, project.id, SystemGroup.PROJECT_ADMINISTRATORS
    )

    with pytest.raises(DmwError) as raised:
        await accounts.group_members.remove_member(acting, administrators, administrator.id)
    assert raised.value.code is ErrorCode.LAST_PROJECT_ADMINISTRATOR

    await accounts.group_members.add_member(acting, administrators, lea.id)
    await accounts.group_members.remove_member(acting, administrators, administrator.id)

    view = await accounts.access_lists.project_list(principal_of(lea), project.id)
    (listed,) = (group for group in view.access.groups if group.group.id == administrators)
    assert listed.members == frozenset({lea.id})


async def test_item_curators_review_only_their_item_and_lose_it_when_they_leave(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    acting = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional sermons")
    # The creator curates every kind through Curators (creator_curates); outside it, an
    # administrator reviews nothing.
    curators = await project_group(accounts, administrator, project.id, SystemGroup.CURATORS)
    await accounts.group_members.remove_member(acting, curators, administrator.id)
    curator = await invite_and_accept(accounts, administrator, "max.curator", project=project)
    contributors = await project_group(
        accounts, administrator, project.id, SystemGroup.CONTRIBUTORS
    )
    workflow_kind = ItemKindName("workflow")
    curated_workflow = ItemResource(project.id, workflow_kind, ItemId.generate())
    other_workflow = ItemResource(project.id, workflow_kind, ItemId.generate())
    await accounts.curators.assign(
        acting, project.id, curator.id, CurationScope(workflow_kind, curated_workflow.item_id)
    )

    assert await accounts.access.can(principal_of(curator), Action.REVIEW_CHANGE, curated_workflow)
    assert not await accounts.access.can(
        principal_of(curator), Action.REVIEW_CHANGE, other_workflow
    )
    assert not await accounts.access.can(acting, Action.REVIEW_CHANGE, curated_workflow), (
        "administrators review only where a group or an assignment lets them"
    )

    await accounts.group_members.remove_member(acting, contributors, curator.id)
    assert not await accounts.access.can(
        principal_of(curator), Action.REVIEW_CHANGE, curated_workflow
    ), "who may no longer view the project reviews nothing in it"
    await join_project_group(accounts, administrator, project.id, SystemGroup.READERS, curator)
    assert not await accounts.access.can(
        principal_of(curator), Action.REVIEW_CHANGE, curated_workflow
    ), "rejoining does not bring an old assignment back"
    assert await accounts.curators.list_assignments(acting, project.id) == []


async def test_outsiders_see_neither_the_project_nor_its_people(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional herbals")
    outsider = await invite_and_accept(accounts, administrator, "ned.outsider")

    with pytest.raises(DmwError) as raised:
        await accounts.access_lists.project_list(principal_of(outsider), project.id)

    assert raised.value.code is ErrorCode.PERMISSION_DENIED
    assert await accounts.projects.list_visible(principal_of(outsider)) == []
    overview = await accounts.projects.get(principal_of(administrator), project.id)
    assert Action.MANAGE_CURATORS in overview.permitted_actions
    assert not await accounts.access.can(
        principal_of(outsider), Action.READ_PROJECT, ProjectResource(project.id)
    )


async def test_the_readable_projects_are_exactly_those_the_read_rule_admits(
    accounts: AccountsModule,
) -> None:
    """SOT-01: Thread search, auto-settle and the connector's workspaces get the projects
    `can(READ_PROJECT)` admits. Someone in a group of an adopted DMW core lists it (F62) but
    reads none of it."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    mia = await invite_and_accept(accounts, administrator, "mia.member")
    gus = await invite_and_accept(accounts, administrator, "gus.grouped")
    own = await create_project(accounts, administrator, "Fictional herbals")
    grouped = await create_project(accounts, administrator, "Fictional charters")
    adopted = await create_project(accounts, administrator, "Fictional basis")
    deleted = await create_project(accounts, administrator, "Fictional drafts")
    for project in (own, adopted, deleted):
        await join_project_group(accounts, administrator, project.id, SystemGroup.CONTRIBUTORS, mia)
    readers = await accounts.groups.create(
        admin,
        GroupName("Fictional readers"),
        project_id=None,
        parent_id=None,
        grants=grants_of(Permission.VIEW),
    )
    await accounts.group_members.add_member(admin, readers.id, gus.id)
    await accounts.group_lists.include(admin, grouped.id, readers.id, {}, reason=None)
    assert await accounts.installation.own_dmw_project(adopted.id) == adopted.id
    await accounts.project_lifecycle.delete(admin, deleted.id, typed_name="Fictional drafts")
    every_project = {own.id, grouped.id, adopted.id, deleted.id}

    for principal in (admin, principal_of(mia), principal_of(gus)):
        readable = {project.id for project in await accounts.projects.list_readable(principal)}
        assert readable == {
            project_id
            for project_id in every_project
            if await accounts.access.can(
                principal, Action.READ_PROJECT, ProjectResource(project_id)
            )
        }
    listed = {project.id for project in await accounts.projects.list_visible(principal_of(mia))}
    assert listed == {own.id, adopted.id}
    assert {project.id for project in await accounts.projects.list_readable(principal_of(mia))} == {
        own.id
    }
    assert {project.id for project in await accounts.projects.list_readable(principal_of(gus))} == {
        grouped.id
    }


async def test_an_inactive_account_cannot_be_put_into_a_projects_group(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional cartularies")
    disabled = await invite_and_accept(accounts, administrator, "dora.disabled")
    acting = principal_of(administrator)
    await accounts.users.disable(acting, disabled.id)
    readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)

    with pytest.raises(DmwError) as raised:
        await accounts.group_members.add_member(acting, readers, disabled.id)

    assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND
    view = await accounts.access_lists.project_list(acting, project.id)
    assert disabled.id not in {person.user_id for person in view.access.people}
