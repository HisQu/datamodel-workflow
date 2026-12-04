"""Who may create projects (J-1): members by default, without a limit, unless the
installation's `[accounts.member_permissions]` says otherwise. The creator joins the project's
Administrators and, by default, its Curators, which curate every item kind (`creator_curates`,
GS-5)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    Action,
    InstallationResource,
    ItemKindName,
    ItemResource,
    PermissionChange,
    ProjectName,
    SystemGroup,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from tests.accounts.support import (
    CREATOR_CURATES_NOTHING,
    PROJECT_CREATION_OFF,
    ControlledClock,
    invite_and_accept,
    open_test_accounts,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import AccessListView, AccountsModule, Project, User
    from dmw.kernel.ids import UserId

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

TWO_PROJECTS_PER_MEMBER = """
[accounts.member_permissions]
project_limit = 2
"""


async def create_as(accounts: AccountsModule, user: User, name: str) -> Project:
    return await accounts.projects.create(principal_of(user), ProjectName(name))


def members_of(view: AccessListView, system: SystemGroup) -> frozenset[UserId]:
    (group,) = (group for group in view.access.groups if group.system is system)
    return group.members


async def refusal_of(accounts: AccountsModule, user: User, name: str) -> ErrorCode:
    with pytest.raises(DmwError) as raised:
        await create_as(accounts, user, name)
    return raised.value.code


async def test_a_member_creates_several_projects_and_administers_them(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    member = await invite_and_accept(accounts, administrator, "mia.member")
    member_principal = principal_of(member)

    assert await accounts.access.can(
        member_principal, Action.CREATE_PROJECT, InstallationResource()
    )
    names = [f"Fictional notebook {number}" for number in range(1, 6)]
    for name in names:
        await create_as(accounts, member, name)

    projects = await accounts.projects.list_visible(member_principal)
    assert [project.name.text for project in projects] == names
    for project in projects:
        assert project.created_by == member.id
        view = await accounts.access_lists.project_list(member_principal, project.id)
        assert [person.user_id for person in view.access.people] == [member.id], (
            "the creator is the project's only person"
        )
        assert members_of(view, SystemGroup.PROJECT_ADMINISTRATORS) == {member.id}


async def test_the_creator_curates_every_item_kind_and_approves_own_changes(
    accounts: AccountsModule,
) -> None:
    """As a repository owner merges on GitHub; administrators' projects alike."""
    administrator = await set_up_administrator(accounts)
    member = await invite_and_accept(accounts, administrator, "mia.member")

    for creator in (member, administrator):
        project = await create_as(accounts, creator, f"Fictional notebook of {creator.id}")
        acting = principal_of(creator)

        view = await accounts.access_lists.project_list(acting, project.id)
        assert members_of(view, SystemGroup.CURATORS) == {creator.id}
        history = await accounts.permission_history.history(acting, project.id, limit=100)
        assert [(event.change, event.user_id) for event in history] == [
            *[(PermissionChange.GROUP_MADE, None)] * 4,  # the starter groups
            (PermissionChange.GROUP_MEMBER_ADDED, creator.id),  # into Administrators
            (PermissionChange.GROUP_MEMBER_ADDED, creator.id),  # into Curators
            (PermissionChange.PROJECT_SETTINGS_CHANGED, None),  # first rules, from defaults
        ], "each group, each person put in and the first rules are in the history (Q-67, ST-1)"
        own_workflow = ItemResource(project.id, ItemKindName("workflow"), ItemId.generate())
        assert await accounts.access.can(acting, Action.REVIEW_CHANGE, own_workflow)


async def test_without_creator_curates_the_creator_curates_nothing(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with open_test_accounts(
        tmp_path, clock, extra_configuration=CREATOR_CURATES_NOTHING
    ) as accounts:
        administrator = await set_up_administrator(accounts)
        project = await create_as(accounts, administrator, "Fictional archive")

        acting = principal_of(administrator)
        view = await accounts.access_lists.project_list(acting, project.id)
        assert members_of(view, SystemGroup.CURATORS) == frozenset()
        own_workflow = ItemResource(project.id, ItemKindName("workflow"), ItemId.generate())
        assert not await accounts.access.can(acting, Action.REVIEW_CHANGE, own_workflow)


async def test_an_installation_can_switch_member_project_creation_off(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with open_test_accounts(
        tmp_path, clock, extra_configuration=PROJECT_CREATION_OFF
    ) as accounts:
        administrator = await set_up_administrator(accounts)
        member = await invite_and_accept(accounts, administrator, "mia.member")

        assert await refusal_of(accounts, member, "Fictional notebook") is (
            ErrorCode.PROJECT_CREATION_NOT_ALLOWED
        )
        assert await accounts.projects.list_visible(principal_of(member)) == []
        await create_as(accounts, administrator, "Fictional archive")


async def test_a_project_limit_refuses_the_member_project_beyond_it(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with open_test_accounts(
        tmp_path, clock, extra_configuration=TWO_PROJECTS_PER_MEMBER
    ) as accounts:
        administrator = await set_up_administrator(accounts)
        member = await invite_and_accept(accounts, administrator, "mia.member")
        await create_as(accounts, member, "Fictional notebook 1")
        await create_as(accounts, member, "Fictional notebook 2")

        assert await refusal_of(accounts, member, "Fictional notebook 3") is (
            ErrorCode.PROJECT_LIMIT_REACHED
        )
        for number in range(1, 4):
            await create_as(accounts, administrator, f"Fictional archive {number}")
