"""Who may create projects (J-1): members by default, without a limit, unless the
installation's `[accounts.member_permissions]` says otherwise. The creator administers the
project and, by default, curates every item kind in it (`creator_curates`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    Action,
    CurationScope,
    InstallationResource,
    ItemKindName,
    ItemResource,
    MembershipGrant,
    PermissionChange,
    ProjectName,
    ProjectRole,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from tests.accounts.support import (
    CREATOR_CURATES_NOTHING,
    PROJECT_CREATION_OFF,
    TEST_CURATABLE_ITEM_KINDS,
    ControlledClock,
    invite_and_accept,
    open_test_accounts,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import AccountsModule, Project, User

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

TWO_PROJECTS_PER_MEMBER = """
[accounts.member_permissions]
project_limit = 2
"""


async def create_as(accounts: AccountsModule, user: User, name: str) -> Project:
    return await accounts.projects.create(principal_of(user), ProjectName(name))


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
        members = await accounts.members.list_members(member_principal, project.id)
        assert [(entry.user.id, entry.role) for entry in members] == [
            (member.id, ProjectRole.PROJECT_ADMINISTRATOR)
        ], "the creator is the project's only member and its project administrator"


async def test_the_creator_curates_every_item_kind_and_approves_own_changes(
    accounts: AccountsModule,
) -> None:
    """As a repository owner merges on GitHub; administrators' projects alike."""
    administrator = await set_up_administrator(accounts)
    member = await invite_and_accept(accounts, administrator, "mia.member")

    for creator in (member, administrator):
        project = await create_as(accounts, creator, f"Fictional notebook of {creator.id}")
        acting = principal_of(creator)

        assignments = await accounts.curators.list_assignments(acting, project.id)
        assert {
            (assignment.user_id, assignment.scope, assignment.assigned_by)
            for assignment in assignments
        } == {
            (creator.id, CurationScope(kind, None), creator.id)
            for kind in TEST_CURATABLE_ITEM_KINDS
        }
        history = await accounts.permission_history.history(acting, project.id, limit=100)
        assert [(event.change, event.user_id) for event in history] == [
            (PermissionChange.MEMBERSHIP_GRANTED, creator.id),
            (PermissionChange.PROJECT_SETTINGS_CHANGED, None),  # first rules, from defaults
            *[(PermissionChange.CURATION_GRANTED, creator.id)] * len(TEST_CURATABLE_ITEM_KINDS),
        ], "each grant and the first rules are in the permission history (Q-67, ST-1)"
        assert history[0].membership == MembershipGrant(role=ProjectRole.PROJECT_ADMINISTRATOR)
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
        assert await accounts.curators.list_assignments(acting, project.id) == []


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
