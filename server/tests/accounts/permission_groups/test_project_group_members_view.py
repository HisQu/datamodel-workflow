"""Issue #334: whoever a project's manager puts into one of its groups can open that project and
finds it in their project list, whichever group it is (a starter group, or one of the project's
own without View). Fictional people only; a disposable database."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import Action, GroupName, ProjectResource
from dmw.accounts.domain.permission_sets import SystemGroup, curating
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    create_project,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule, GroupId, Project, User

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _opens_and_lists(accounts: AccountsModule, person: User, project: Project) -> bool:
    principal = principal_of(person)
    listed = {listed.id for listed in await accounts.projects.list_visible(principal)}
    opens = await accounts.access.can(principal, Action.READ_PROJECT, ProjectResource(project.id))
    return opens and project.id in listed


@pytest.mark.parametrize(
    "starter",
    [
        SystemGroup.PROJECT_ADMINISTRATORS,
        SystemGroup.CURATORS,
        SystemGroup.CONTRIBUTORS,
        SystemGroup.READERS,
    ],
)
async def test_a_person_added_to_any_starter_group_opens_the_project(
    accounts: AccountsModule, starter: SystemGroup
) -> None:
    ada = await set_up_administrator(accounts)
    project = await create_project(accounts, ada, "Fictional letters")
    kim = await invite_and_accept(accounts, ada, "kim.newcomer")
    group: GroupId = await project_group(accounts, ada, project.id, starter)

    await accounts.group_members.add_member(principal_of(ada), group, kim.id)

    assert await _opens_and_lists(accounts, kim, project)


async def test_a_person_added_to_a_project_group_without_view_opens_the_project(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    project = await create_project(accounts, ada, "Fictional letters")
    kim = await invite_and_accept(accounts, ada, "kim.newcomer")
    kind = min(TEST_CURATABLE_ITEM_KINDS, key=str)
    checkers = await accounts.groups.create(
        principal_of(ada),
        GroupName("Fictional checkers"),
        project_id=project.id,
        parent_id=None,
        grants=curating({kind}),
    )

    await accounts.group_members.add_member(principal_of(ada), checkers.id, kim.id)

    assert await _opens_and_lists(accounts, kim, project)
