"""Projects, members and curators: the stored side of FR-ACCESS-3."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    Action,
    CurationScope,
    GroupName,
    ItemKindName,
    ItemResource,
    ProjectResource,
    ProjectRole,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from tests.accounts.support import (
    create_project,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_the_last_project_administrator_cannot_leave_or_be_demoted(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional chronicles")
    member = await invite_and_accept(accounts, administrator, "lea.reader", project=project)
    acting = principal_of(administrator)

    async def last_administrators() -> dict[str, bool]:
        listed = await accounts.members.list_members(acting, project.id)
        return {str(entry.user.display_name): entry.last_project_administrator for entry in listed}

    assert await last_administrators() == {"Ada Admin": True, "Lea Reader": False}
    for attempt in (
        accounts.members.change_role(acting, project.id, administrator.id, ProjectRole.READER),
        accounts.members.remove(acting, project.id, administrator.id),
    ):
        with pytest.raises(DmwError) as raised:
            await attempt
        assert raised.value.code is ErrorCode.LAST_PROJECT_ADMINISTRATOR

    await accounts.members.change_role(
        acting, project.id, member.id, ProjectRole.PROJECT_ADMINISTRATOR
    )
    assert await last_administrators() == {"Ada Admin": False, "Lea Reader": False}
    await accounts.members.remove(acting, project.id, administrator.id)
    remaining = await accounts.members.list_members(principal_of(member), project.id)
    assert [
        (entry.user.id, entry.role, entry.last_project_administrator) for entry in remaining
    ] == [(member.id, ProjectRole.PROJECT_ADMINISTRATOR, True)]


async def test_curators_review_only_their_scope_and_lose_it_when_removed(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional sermons")
    # The creator curates every kind (creator_curates); without those ordinary assignments,
    # an administrator reviews nothing.
    for creator_curation in await accounts.curators.list_assignments(
        principal_of(administrator), project.id
    ):
        await accounts.curators.remove(principal_of(administrator), project.id, creator_curation.id)
    curator = await invite_and_accept(accounts, administrator, "max.curator", project=project)
    workflow_kind = ItemKindName("workflow")
    curated_workflow = ItemResource(project.id, workflow_kind, ItemId.generate())
    other_workflow = ItemResource(project.id, workflow_kind, ItemId.generate())
    await accounts.curators.assign(
        principal_of(administrator),
        project.id,
        curator.id,
        CurationScope(workflow_kind, curated_workflow.item_id),
    )

    assert await accounts.access.can(principal_of(curator), Action.REVIEW_CHANGE, curated_workflow)
    assert not await accounts.access.can(
        principal_of(curator), Action.REVIEW_CHANGE, other_workflow
    )
    assert not await accounts.access.can(
        principal_of(administrator), Action.REVIEW_CHANGE, curated_workflow
    ), "administrators review only where assigned"

    await accounts.members.remove(principal_of(administrator), project.id, curator.id)
    await accounts.members.add(
        principal_of(administrator), project.id, user_id=curator.id, role=ProjectRole.READER
    )
    assert not await accounts.access.can(
        principal_of(curator), Action.REVIEW_CHANGE, curated_workflow
    ), "rejoining does not bring an old assignment back"
    assert await accounts.curators.list_assignments(principal_of(administrator), project.id) == []


async def test_non_members_see_neither_the_project_nor_its_members(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional herbals")
    outsider = await invite_and_accept(accounts, administrator, "ned.outsider")

    with pytest.raises(DmwError) as raised:
        await accounts.members.list_members(principal_of(outsider), project.id)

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
    `can(READ_PROJECT)` admits. A member of an adopted DMW core lists it (F62) but reads none
    of it."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    mia = await invite_and_accept(accounts, administrator, "mia.member")
    gus = await invite_and_accept(accounts, administrator, "gus.grouped")
    own = await create_project(accounts, administrator, "Fictional herbals")
    grouped = await create_project(accounts, administrator, "Fictional charters")
    adopted = await create_project(accounts, administrator, "Fictional basis")
    deleted = await create_project(accounts, administrator, "Fictional drafts")
    for project in (own, adopted, deleted):
        await accounts.members.add(admin, project.id, user_id=mia.id, role=ProjectRole.CONTRIBUTOR)
    readers = await accounts.groups.create(
        admin, GroupName("Fictional readers"), project_id=None, parent_id=None
    )
    await accounts.groups.add_member(admin, readers.id, gus.id)
    await accounts.groups.give_role(admin, grouped.id, readers.id, ProjectRole.READER)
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


async def test_an_inactive_account_cannot_be_added(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional cartularies")
    disabled = await invite_and_accept(accounts, administrator, "dora.disabled")
    acting = principal_of(administrator)
    await accounts.users.disable(acting, disabled.id)

    with pytest.raises(DmwError) as raised:
        await accounts.members.add(acting, project.id, user_id=disabled.id, role=ProjectRole.READER)

    assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND
    members = await accounts.members.list_members(acting, project.id)
    assert disabled.id not in {member.user.id for member in members}
