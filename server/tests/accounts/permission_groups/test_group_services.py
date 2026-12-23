"""Groups as permission sets through module A's services (permissions revision 3; accepted by
Johannes on 1 Nov 2026): a new project's starter groups, putting people in and out, the one
grant check, the reason the server's keys need, a project's Administrators, the order's
revision, an included group's overrides, the access panel, reviewing, suggestions, reviewers
and the history. Fictional people only; a disposable database."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    Action,
    GroupName,
    ItemResource,
)
from dmw.accounts.domain.permission_sets import Grant, Override, Permission, SystemGroup, grants_of
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from tests.accounts.permission_groups.support import leads, may, refusal_code
from tests.accounts.support import (
    CLIENT_ADDRESS,
    TEST_CURATABLE_ITEM_KINDS,
    create_project,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_new_project_starts_with_its_starter_groups_and_its_creator_in_them(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    project = await create_project(accounts, ada, "Fictional letters")

    view = await accounts.access_lists.project_list(principal_of(ada), project.id)

    systems = [group.system for group in view.access.groups]
    assert systems == [
        SystemGroup.PROJECT_ADMINISTRATORS,
        SystemGroup.CURATORS,
        SystemGroup.CONTRIBUTORS,
        SystemGroup.READERS,
    ]
    administrators = view.access.groups[0]
    assert ada.id in administrators.members
    assert Grant(Permission.RELEASE) in administrators.effective
    assert await may(accounts, ada, Action.MAKE_RELEASE, project)


async def test_putting_someone_into_contributors_lets_them_propose_and_taking_them_out_ends_it(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    pia = await invite_and_accept(accounts, ada, "pia.person")
    contributors = await project_group(accounts, ada, project.id, SystemGroup.CONTRIBUTORS)

    before = await may(accounts, pia, Action.PROPOSE_CHANGE, project)
    await accounts.group_members.add_member(admin, contributors, pia.id)
    during = await may(accounts, pia, Action.PROPOSE_CHANGE, project)
    await accounts.group_members.remove_member(admin, contributors, pia.id)
    after = await may(accounts, pia, Action.PROPOSE_CHANGE, project)

    assert (before, during, after) == (False, True, False)


async def test_a_manager_cannot_give_what_they_dont_hold(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    lea = await invite_and_accept(accounts, ada, "lea.lead")
    pia = await invite_and_accept(accounts, ada, "pia.person")
    await leads(accounts, admin, project, lea)
    readers = await project_group(accounts, ada, project.id, SystemGroup.READERS)
    await accounts.groups.set_grants(
        admin, readers, grants_of(Permission.VIEW, Permission.RELEASE), reason=None
    )

    with pytest.raises(DmwError) as raised:
        await accounts.group_members.add_member(principal_of(lea), readers, pia.id)

    assert raised.value.code is ErrorCode.PERMISSION_DENIED
    assert raised.value.details["reason"] == "grant_authority"


async def test_a_group_with_the_servers_keys_takes_whom_its_managers_choose(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    lea = await invite_and_accept(accounts, ada, "lea.lead")
    pia = await invite_and_accept(accounts, ada, "pia.person")
    await leads(accounts, admin, project, lea)
    agents = await accounts.groups.create(
        admin,
        GroupName("Fictional agents"),
        project_id=project.id,
        parent_id=None,
        grants=grants_of(Permission.VIEW),
    )
    await accounts.groups.set_grants(
        admin,
        agents.id,
        grants_of(Permission.VIEW, Permission.SERVER_KEYS),
        reason="Agents run on the server's keys for the transcription sprint.",
    )

    await accounts.group_members.add_member(principal_of(lea), agents.id, pia.id)

    assert await may(accounts, pia, Action.USE_SERVER_KEYS, project)


async def test_switching_on_the_servers_keys_needs_a_reason(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    contributors = await project_group(accounts, ada, project.id, SystemGroup.CONTRIBUTORS)
    keys = grants_of(Permission.VIEW, Permission.PROPOSE, Permission.SERVER_KEYS)

    without = await refusal_code(accounts.groups.set_grants(admin, contributors, keys, reason=None))
    at_creation = await refusal_code(
        accounts.groups.create(
            admin,
            GroupName("Fictional runners"),
            project_id=project.id,
            parent_id=None,
            grants=keys,
        )
    )
    await accounts.groups.set_grants(admin, contributors, keys, reason="Contributors run agents.")

    assert (without, at_creation) == (ErrorCode.INVALID_VALUE, ErrorCode.INVALID_VALUE)


async def test_a_projects_administrators_keep_a_direct_active_member(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    administrators = await project_group(
        accounts, ada, project.id, SystemGroup.PROJECT_ADMINISTRATORS
    )

    code = await refusal_code(accounts.group_members.remove_member(admin, administrators, ada.id))

    assert code is ErrorCode.LAST_PROJECT_ADMINISTRATOR


async def test_a_reorder_against_an_old_revision_is_refused(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    view = await accounts.access_lists.project_list(admin, project.id)
    first, curators, contributors, readers = (group.group.id for group in view.access.groups)
    moved = (first, contributors, curators, readers)

    revision = await accounts.group_lists.reorder(
        admin, project.id, moved, revision=view.access.revision
    )
    stale = await refusal_code(
        accounts.group_lists.reorder(admin, project.id, moved, revision=view.access.revision)
    )

    assert revision == view.access.revision + 1
    assert stale is ErrorCode.GROUP_ORDER_CONFLICT


async def test_an_included_installation_group_gives_its_grants_there_as_overridden(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    letters = await create_project(accounts, ada, "Fictional letters")
    register = await create_project(accounts, ada, "Fictional register")
    emil = await invite_and_accept(accounts, ada, "emil.historian")
    historians = await accounts.groups.create(
        admin,
        GroupName("Fictional historians"),
        project_id=None,
        parent_id=None,
        grants=grants_of(Permission.VIEW, Permission.PROPOSE),
    )
    await accounts.group_members.add_member(admin, historians.id, emil.id)

    await accounts.group_lists.include(
        admin, letters.id, historians.id, {Grant(Permission.PROPOSE): Override.OFF}, reason=None
    )

    assert await may(accounts, emil, Action.READ_PROJECT, letters)
    assert not await may(accounts, emil, Action.PROPOSE_CHANGE, letters)
    assert not await may(accounts, emil, Action.READ_PROJECT, register)


async def test_a_projects_list_offers_an_included_groups_members_where_putting_someone_in_works(
    accounts: AccountsModule,
) -> None:
    """The project's list marks an included installation group's members changeable exactly for
    whom the member route accepts it (Johannes, 4 Nov: "why can't i add people to the RG
    group?"): an administrator; not Lea, who manages the project's people and may switch the
    group here, but doesn't manage the installation's accounts."""
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    lea = await invite_and_accept(accounts, ada, "lea.lead")
    pia = await invite_and_accept(accounts, ada, "pia.person")
    await leads(accounts, admin, project, lea)
    register = await accounts.groups.create(
        admin,
        GroupName("Fictional register"),
        project_id=None,
        parent_id=None,
        grants=grants_of(Permission.VIEW),
    )
    await accounts.group_lists.include(admin, project.id, register.id, {}, reason=None)

    by_lea = await accounts.access_lists.project_list(principal_of(lea), project.id)
    by_ada = await accounts.access_lists.project_list(admin, project.id)
    lea_sees = next(group for group in by_lea.access.groups if group.group.id == register.id)
    ada_sees = next(group for group in by_ada.access.groups if group.group.id == register.id)
    refused = await refusal_code(
        accounts.group_members.add_member(principal_of(lea), register.id, pia.id)
    )
    await accounts.group_members.add_member(admin, register.id, pia.id)

    assert (lea_sees.manageable, lea_sees.members_manageable) == (True, False)
    assert refused is ErrorCode.PERMISSION_DENIED
    assert ada_sees.members_manageable
    assert await may(accounts, pia, Action.READ_PROJECT, project)


async def test_the_list_never_offers_to_take_out_whom_the_member_route_keeps(
    accounts: AccountsModule,
) -> None:
    """A project's last active administrator stays (GS-3, F12): the list doesn't offer to take
    Ada out of the project's Administrators, as the route refuses it."""
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    administrators = await project_group(
        accounts, ada, project.id, SystemGroup.PROJECT_ADMINISTRATORS
    )

    view = await accounts.access_lists.project_list(admin, project.id)
    listed = next(group for group in view.access.groups if group.group.id == administrators)
    refused = await refusal_code(
        accounts.group_members.remove_member(admin, administrators, ada.id)
    )

    assert ada.id in listed.members
    assert ada.id not in listed.removable_members
    assert refused is ErrorCode.LAST_PROJECT_ADMINISTRATOR


async def test_a_persons_card_offers_the_groups_the_member_route_puts_them_into(
    accounts: AccountsModule,
) -> None:
    """The card offers Lea, who manages the project's people without making releases, only
    groups putting Pia into gives nothing Lea may not give (GS-4): not Readers once it makes
    releases, which the route refuses; Ada, an administrator, is offered it."""
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    lea = await invite_and_accept(accounts, ada, "lea.lead")
    pia = await invite_and_accept(accounts, ada, "pia.person")
    await leads(accounts, admin, project, lea)
    readers = await project_group(accounts, ada, project.id, SystemGroup.READERS)
    await accounts.groups.set_grants(
        admin, readers, grants_of(Permission.VIEW, Permission.RELEASE), reason=None
    )

    by_lea = await accounts.access_lists.person_panel(principal_of(lea), project.id, pia.id)
    by_ada = await accounts.access_lists.person_panel(admin, project.id, pia.id)
    refused = await refusal_code(
        accounts.group_members.add_member(principal_of(lea), readers, pia.id)
    )

    assert readers not in by_lea.panel.group_changes.addable
    assert refused is ErrorCode.PERMISSION_DENIED
    assert readers in by_ada.panel.group_changes.addable


async def test_the_access_panel_names_the_group_that_gives_a_permission_and_those_that_would(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    dora = await invite_and_accept(accounts, ada, "dora.contributor", project=project)
    contributors = await project_group(accounts, ada, project.id, SystemGroup.CONTRIBUTORS)
    administrators = await project_group(
        accounts, ada, project.id, SystemGroup.PROJECT_ADMINISTRATORS
    )

    view = await accounts.access_lists.person_panel(admin, project.id, dora.id)

    lines = {line.grant: line for line in view.panel.lines}
    propose = lines[Grant(Permission.PROPOSE)]
    release = lines[Grant(Permission.RELEASE)]
    assert propose.decision.allowed
    assert [source.group_id for source in propose.sources] == [contributors]
    assert not release.decision.allowed
    assert administrators in release.with_it


async def test_reviewing_needs_curate_for_the_kind_and_curators_alone_give_it(
    accounts: AccountsModule,
) -> None:
    """Reviewing needs Curate for the item's kind: Readers alone don't give it. Curators alone
    do since #334, as every project group gives View (GS-1, GS-2); before, a person in Curators
    only could not review until a group with View was added."""
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    rob = await invite_and_accept(accounts, ada, "rob.reviewer")
    tia = await invite_and_accept(accounts, ada, "tia.reader")
    curators = await project_group(accounts, ada, project.id, SystemGroup.CURATORS)
    readers = await project_group(accounts, ada, project.id, SystemGroup.READERS)
    kind = min(TEST_CURATABLE_ITEM_KINDS, key=str)
    item = ItemResource(project_id=project.id, item_kind=kind, item_id=ItemId.generate())

    await accounts.group_members.add_member(admin, curators, rob.id)
    await accounts.group_members.add_member(admin, readers, tia.id)
    curator = await accounts.access.can(principal_of(rob), Action.REVIEW_CHANGE, item)
    reader = await accounts.access.can(principal_of(tia), Action.REVIEW_CHANGE, item)

    assert (curator, reader) == (True, False)


async def test_the_history_says_what_someone_held_at_a_time(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    pia = await invite_and_accept(accounts, ada, "pia.person")
    contributors = await project_group(accounts, ada, project.id, SystemGroup.CONTRIBUTORS)

    clock.advance(timedelta(minutes=1))
    await accounts.group_members.add_member(admin, contributors, pia.id)
    clock.advance(timedelta(minutes=1))
    while_in = clock.now()
    clock.advance(timedelta(minutes=1))
    await accounts.group_members.remove_member(admin, contributors, pia.id)
    clock.advance(timedelta(minutes=1))

    then = await accounts.permission_history.permissions_at(admin, project.id, while_in)
    now = await accounts.permission_history.permissions_at(admin, project.id, clock.now())

    assert Grant(Permission.PROPOSE) in then.held[pia.id]
    assert pia.id not in now.held


async def test_suggestions_for_a_group_leave_out_its_members_and_need_managing_it(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    dora = await invite_and_accept(accounts, ada, "dora.contributor", project=project)
    contributors = await project_group(accounts, ada, project.id, SystemGroup.CONTRIBUTORS)
    readers = await project_group(accounts, ada, project.id, SystemGroup.READERS)

    for_readers = await accounts.group_members.suggest(admin, readers, "dora", CLIENT_ADDRESS)
    for_contributors = await accounts.group_members.suggest(
        admin, contributors, "dora", CLIENT_ADDRESS
    )
    by_dora = await refusal_code(
        accounts.group_members.suggest(principal_of(dora), readers, "dora", CLIENT_ADDRESS)
    )

    assert [suggestion.user_id for suggestion in for_readers] == [dora.id]
    assert for_contributors == []
    assert by_dora is ErrorCode.PERMISSION_DENIED


async def test_the_reviewers_of_an_item_are_who_may_review_it_now(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    dora = await invite_and_accept(accounts, ada, "dora.contributor", project=project)
    rob = await invite_and_accept(accounts, ada, "rob.reviewer", project=project)
    curators = await project_group(accounts, ada, project.id, SystemGroup.CURATORS)
    await accounts.group_members.add_member(admin, curators, rob.id)
    kind = min(TEST_CURATABLE_ITEM_KINDS, key=str)

    reviewers = await accounts.access_lists.reviewers(admin, project.id, kind, ItemId.generate())

    ids = {user.id for user in reviewers}
    assert rob.id in ids
    assert dora.id not in ids


async def test_dmws_own_groups_keep_their_names(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    readers = await project_group(accounts, ada, project.id, SystemGroup.READERS)

    code = await refusal_code(
        accounts.groups.change(admin, readers, name=GroupName("Fictional guests"), parent_id=None)
    )

    assert code is ErrorCode.INVALID_VALUE
