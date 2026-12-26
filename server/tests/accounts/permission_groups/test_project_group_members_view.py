"""Issue #334 (accounts.md GS-1, GS-2, GS-5; PRV-173): whoever is put into one of a project's
own groups can open that project and finds it in their project list, whichever group it is (a
starter group, or one of the project's own without View); the group's page shows View locked
on. An installation group the project includes gives View only as its inclusion says, and
Everyone gains nothing. Fictional people only; a disposable database."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import Action, CurationScope, GroupName, ProjectResource
from dmw.accounts.domain.permission_sets import (
    Grant,
    Override,
    Permission,
    SystemGroup,
    curating,
    grants_of,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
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

STARTER_GROUPS = [
    SystemGroup.PROJECT_ADMINISTRATORS,
    SystemGroup.CURATORS,
    SystemGroup.CONTRIBUTORS,
    SystemGroup.READERS,
]


async def _reach(accounts: AccountsModule, person: User, project: Project) -> tuple[bool, bool]:
    """Whether the person opens the project, and whether their project list holds it."""
    principal = principal_of(person)
    listed = {listed.id for listed in await accounts.projects.list_visible(principal)}
    opens = await accounts.access.can(principal, Action.READ_PROJECT, ProjectResource(project.id))
    return opens, project.id in listed


@pytest.mark.parametrize("starter", STARTER_GROUPS)
async def test_a_person_added_to_any_starter_group_opens_the_project(
    accounts: AccountsModule, starter: SystemGroup
) -> None:
    ada = await set_up_administrator(accounts)
    project = await create_project(accounts, ada, "Fictional letters")
    kim = await invite_and_accept(accounts, ada, "kim.newcomer")
    group: GroupId = await project_group(accounts, ada, project.id, starter)

    await accounts.group_members.add_member(principal_of(ada), group, kim.id)

    assert await _reach(accounts, kim, project) == (True, True)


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

    assert await _reach(accounts, kim, project) == (True, True)


async def test_every_project_group_shows_view_on_and_locked(accounts: AccountsModule) -> None:
    """The Access page shows what a project group gives through its `fixed` set; nothing on
    the page changes but that View is on and can't be switched off."""
    ada = await set_up_administrator(accounts)
    project = await create_project(accounts, ada, "Fictional letters")
    kind = min(TEST_CURATABLE_ITEM_KINDS, key=str)
    await accounts.groups.create(
        principal_of(ada),
        GroupName("Fictional checkers"),
        project_id=project.id,
        parent_id=None,
        grants=curating({kind}),
    )

    view = await accounts.access_lists.project_list(principal_of(ada), project.id)

    own = [group for group in view.access.groups if group.group.project_id == project.id]
    assert len(own) == len(STARTER_GROUPS) + 1
    for group in own:
        assert Grant(Permission.VIEW) in group.fixed
        assert Grant(Permission.VIEW) in group.effective


async def test_an_included_installation_group_with_view_off_here_does_not_open_the_project(
    accounts: AccountsModule,
) -> None:
    """GS-1: a project switches an included installation group's grants on or off there; View
    switched off stays off, whatever else is switched on. Everyone gains nothing either."""
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    emil = await invite_and_accept(accounts, ada, "emil.editor")
    olga = await invite_and_accept(accounts, ada, "olga.outside")
    kind = min(TEST_CURATABLE_ITEM_KINDS, key=str)
    editors = await accounts.groups.create(
        admin,
        GroupName("Fictional editors"),
        project_id=None,
        parent_id=None,
        grants=grants_of(Permission.VIEW),
    )
    await accounts.group_members.add_member(admin, editors.id, emil.id)

    await accounts.group_lists.include(
        admin,
        project.id,
        editors.id,
        {Grant(Permission.VIEW): Override.OFF, Grant(Permission.CURATE, kind): Override.ON},
        reason=None,
    )

    assert await _reach(accounts, emil, project) == (False, False)
    assert await _reach(accounts, olga, project) == (False, False)

    # Who may not view it can be made curator of no single item: the panel says so beforehand.
    cleo = await invite_and_accept(accounts, ada, "cleo.contributor", project=project)
    for person, eligible in ((emil, False), (cleo, True)):
        panel = await accounts.access_lists.person_panel(admin, project.id, person.id)
        assert panel.may_curate_items is eligible
    with pytest.raises(DmwError) as refused:
        await accounts.curators.assign(
            admin, project.id, emil.id, CurationScope(kind, ItemId.generate())
        )
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
