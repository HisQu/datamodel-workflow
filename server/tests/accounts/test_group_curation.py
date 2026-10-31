"""A project gives a group curation as it gives a role (F18: "a role, curation or merge rule";
F133: "get people to be able to be curator"; built provisionally): everyone the group reaches
reviews the kinds it curates there, a review keeps what let its reviewer decide, and the
history says what the group curated when. The project's people list says who holds what and
through which group, as the server's own `can` answers it. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import GroupName, ItemKindName, PermissionChange, ProjectRole
from dmw.accounts.domain.groups import GroupCurationReference
from dmw.accounts.domain.permissions import Action, ItemResource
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

TOOL = ItemKindName("tool")
STEP = ItemKindName("step")


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_groups_curation_reaches_everyone_in_it_and_in_the_groups_inside(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional register")
    staff = await accounts.groups.create(
        admin, GroupName("Fictional staff"), project_id=None, parent_id=None
    )
    editors = await accounts.groups.create(
        admin, GroupName("Fictional editors"), project_id=None, parent_id=staff.id
    )
    eda = await invite_and_accept(accounts, administrator, "eda.editor")
    await accounts.groups.add_member(admin, editors.id, eda.id)
    await accounts.groups.give_role(admin, project.id, staff.id, ProjectRole.CONTRIBUTOR)
    tool = ItemResource(project_id=project.id, item_kind=TOOL, item_id=ItemId.generate())
    step = ItemResource(project_id=project.id, item_kind=STEP, item_id=ItemId.generate())
    assert not await accounts.access.can(principal_of(eda), Action.REVIEW_CHANGE, tool)

    await accounts.groups.set_curation(admin, project.id, staff.id, frozenset({TOOL}))

    assert await accounts.access.can(principal_of(eda), Action.REVIEW_CHANGE, tool)
    assert not await accounts.access.can(principal_of(eda), Action.REVIEW_CHANGE, step)
    # Every reader of kind curators (the process graph, source pushes) agrees with `can`.
    assert eda.id in (await accounts.curators.kind_curators(project.id))["tool"]
    grants = await accounts.access.covering_grants(principal_of(eda), tool)
    assert grants == (GroupCurationReference(group_id=staff.id, item_kind=TOOL),)
    assert str(grants[0]) == f"group:{staff.id}:tool"
    with pytest.raises(DmwError) as unchanged:
        await accounts.groups.set_curation(admin, project.id, staff.id, frozenset({TOOL}))
    assert unchanged.value.code is ErrorCode.INVALID_VALUE

    await accounts.groups.set_curation(admin, project.id, staff.id, frozenset())

    assert not await accounts.access.can(principal_of(eda), Action.REVIEW_CHANGE, tool)
    assert eda.id not in (await accounts.curators.kind_curators(project.id)).get("tool", ())
    recorded = [
        event.group_curation
        for event in await accounts.permission_history.history(admin, project.id, limit=50)
        if event.change is PermissionChange.GROUP_CURATION_CHANGED
    ]
    assert [(record.group_name, record.kinds) for record in recorded if record is not None] == [
        ("Fictional staff", frozenset({TOOL})),
        ("Fictional staff", frozenset()),
    ]


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_curation_without_a_role_lets_nobody_in(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional register")
    readers = await accounts.groups.create(
        admin, GroupName("Fictional outsiders"), project_id=None, parent_id=None
    )
    olaf = await invite_and_accept(accounts, administrator, "olaf.outside")
    await accounts.groups.add_member(admin, readers.id, olaf.id)

    await accounts.groups.set_curation(admin, project.id, readers.id, frozenset({TOOL}))

    tool = ItemResource(project_id=project.id, item_kind=TOOL, item_id=ItemId.generate())
    assert not await accounts.access.can(principal_of(olaf), Action.REVIEW_CHANGE, tool)
    people = await accounts.members.people_with_access(admin, project.id)
    assert olaf.id not in {person.user.id for person in people}
    assert olaf.id not in (await accounts.curators.kind_curators(project.id)).get("tool", ())
    shown = await accounts.groups.project_groups(admin, project.id)
    entry = next(entry for entry in shown if entry.group.id == readers.id)
    assert (entry.role, entry.curated_kinds) == (None, frozenset({TOOL}))


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_people_list_says_who_holds_what_and_through_which_group(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional register")
    lea = await invite_and_accept(
        accounts, administrator, "lea.reader", project=project, role=ProjectRole.READER
    )
    emil = await invite_and_accept(accounts, administrator, "emil.group")
    historians = await accounts.groups.create(
        admin, GroupName("Fictional historians"), project_id=None, parent_id=None
    )
    await accounts.groups.add_member(admin, historians.id, emil.id)
    await accounts.groups.add_member(admin, historians.id, lea.id)
    await accounts.groups.give_role(admin, project.id, historians.id, ProjectRole.CONTRIBUTOR)
    await accounts.groups.set_curation(admin, project.id, historians.id, frozenset({TOOL}))

    people = {
        str(person.user.display_name): person
        for person in await accounts.members.people_with_access(principal_of(lea), project.id)
    }

    assert set(people) == {"Ada Admin", "Emil Group", "Lea Reader"}
    creator, by_group, both = people["Ada Admin"], people["Emil Group"], people["Lea Reader"]
    assert (by_group.holding.role, by_group.holding.own_role) == (ProjectRole.CONTRIBUTOR, None)
    assert [source.group.name.text for source in by_group.holding.sources] == [
        "Fictional historians"
    ]
    assert by_group.holding.curated_kinds == frozenset({TOOL})
    assert Action.PROPOSE_CHANGE in by_group.actions
    assert Action.MAKE_RELEASE not in by_group.actions
    assert (both.holding.role, both.holding.own_role) == (
        ProjectRole.CONTRIBUTOR,
        ProjectRole.READER,
    )
    assert creator.holding.last_project_administrator
    assert Action.MAKE_RELEASE in creator.actions
    assert not by_group.holding.last_project_administrator

    # A disabled account keeps what it holds and may do nothing: it can't sign in.
    await accounts.users.disable(admin, emil.id)
    (disabled,) = [
        person
        for person in await accounts.members.people_with_access(principal_of(lea), project.id)
        if person.user.id == emil.id
    ]
    assert disabled.holding.role is ProjectRole.CONTRIBUTOR
    assert (disabled.actions, disabled.waits_for) == (frozenset(), None)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_deleting_a_group_takes_its_curation_and_says_so(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional register")
    gone = await accounts.groups.create(
        admin, GroupName("Fictional gone"), project_id=None, parent_id=None
    )
    await accounts.groups.set_curation(admin, project.id, gone.id, frozenset({TOOL, STEP}))

    await accounts.groups.delete(admin, gone.id)

    events = await accounts.permission_history.history(admin, project.id, limit=50)
    last = [event for event in events if event.change is PermissionChange.GROUP_CURATION_CHANGED]
    assert last[-1].group_curation is not None
    assert (last[-1].group_curation.group_name, last[-1].group_curation.kinds) == (
        "Fictional gone",
        frozenset(),
    )
    assert all(
        entry.group.id != gone.id
        for entry in await accounts.groups.project_groups(admin, project.id)
    )
