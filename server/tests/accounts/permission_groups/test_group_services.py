"""Groups as permission sets through module A's services (permissions revision 3; accepted by
Johannes on 1 Nov 2026): a new project's starter groups, putting people in and out, the one
grant check, the reason the server's keys need, the invariants, the order's revision, an
included group's overrides, the installation's Administrators, the access panel, invitations
and the history. Fictional people only; a disposable database."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AccountRole,
    Action,
    DisplayName,
    GroupName,
    ItemResource,
    ProjectResource,
    ProjectRole,
)
from dmw.accounts.domain.invitations import InvitationTerms, InvitedMembership
from dmw.accounts.domain.permission_sets import Grant, Override, Permission, SystemGroup, grants_of
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from tests.accounts.support import (
    CLIENT_ADDRESS,
    PASSWORD,
    TEST_CURATABLE_ITEM_KINDS,
    create_project,
    email,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from dmw.accounts import AccountsModule, Principal, Project, User
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.kernel.ids import ProjectId
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _starter(
    accounts: AccountsModule, viewer: Principal, project_id: ProjectId, system: SystemGroup
) -> GroupId:
    view = await accounts.access_lists.project_list(viewer, project_id)
    return next(group.group.id for group in view.access.groups if group.system is system)


async def _may(accounts: AccountsModule, user: User, action: Action, project: Project) -> bool:
    return await accounts.access.can(principal_of(user), action, ProjectResource(project.id))


async def _code(call: Awaitable[object]) -> ErrorCode:
    """The code of the error the call raises."""
    with pytest.raises(DmwError) as raised:
        await call
    return raised.value.code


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
    assert await _may(accounts, ada, Action.MAKE_RELEASE, project)


async def test_putting_someone_into_contributors_lets_them_propose_and_taking_them_out_ends_it(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    pia = await invite_and_accept(accounts, ada, "pia.person")
    contributors = await _starter(accounts, admin, project.id, SystemGroup.CONTRIBUTORS)

    before = await _may(accounts, pia, Action.PROPOSE_CHANGE, project)
    await accounts.group_members.add_member(admin, contributors, pia.id)
    during = await _may(accounts, pia, Action.PROPOSE_CHANGE, project)
    await accounts.group_members.remove_member(admin, contributors, pia.id)
    after = await _may(accounts, pia, Action.PROPOSE_CHANGE, project)

    assert (before, during, after) == (False, True, False)


async def _leads(
    accounts: AccountsModule, admin: Principal, project: Project, lead: User
) -> GroupId:
    """A project group right below Administrators, with View, Propose and Manage people."""
    leads = await accounts.groups.create(
        admin,
        GroupName("Fictional leads"),
        project_id=project.id,
        parent_id=None,
        grants=grants_of(Permission.VIEW, Permission.PROPOSE, Permission.MANAGE_PEOPLE),
    )
    await accounts.group_members.add_member(admin, leads.id, lead.id)
    view = await accounts.access_lists.project_list(admin, project.id)
    order = [group.group.id for group in view.access.groups]
    order.remove(leads.id)
    order.insert(1, leads.id)
    await accounts.group_lists.reorder(admin, project.id, order, revision=view.access.revision)
    return leads.id


async def test_a_manager_cannot_give_what_they_dont_hold(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    lea = await invite_and_accept(accounts, ada, "lea.lead")
    pia = await invite_and_accept(accounts, ada, "pia.person")
    await _leads(accounts, admin, project, lea)
    readers = await _starter(accounts, admin, project.id, SystemGroup.READERS)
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
    await _leads(accounts, admin, project, lea)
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

    assert await _may(accounts, pia, Action.USE_SERVER_KEYS, project)


async def test_only_administrators_invite_administrators(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    kim = await invite_and_accept(accounts, ada, "kim.keeper")
    keepers = await accounts.groups.create(
        admin,
        GroupName("Fictional account keepers"),
        project_id=None,
        parent_id=None,
        grants=grants_of(Permission.MANAGE_ACCOUNTS),
    )
    await accounts.group_members.add_member(admin, keepers.id, kim.id)

    code = await _code(
        accounts.invitations.invite(
            principal_of(kim),
            InvitationTerms(
                email=email("new.admin"), account_role=AccountRole.ADMINISTRATOR, membership=None
            ),
        )
    )

    assert code is ErrorCode.PERMISSION_DENIED


async def test_disabling_needs_the_rank_and_keeps_the_active_administrators(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    kim = await invite_and_accept(accounts, ada, "kim.keeper")
    ben = await invite_and_accept(accounts, ada, "ben.backup")
    keepers = await accounts.groups.create(
        admin,
        GroupName("Fictional account keepers"),
        project_id=None,
        parent_id=None,
        grants=grants_of(Permission.MANAGE_ACCOUNTS),
    )
    await accounts.group_members.add_member(admin, keepers.id, kim.id)
    view = await accounts.access_lists.installation_list(admin)
    administrators = next(
        group.group.id for group in view.access.groups if group.system is SystemGroup.ADMINISTRATORS
    )
    await accounts.group_members.add_member(admin, administrators, ben.id)
    await create_project(accounts, ada, "Fictional letters")

    by_keeper = await _code(accounts.users.disable(principal_of(kim), ada.id))
    # Sessions read the account's role anew; ben's record from before still says member.
    as_administrator = await accounts.users.active_principal(ben.id)
    assert as_administrator is not None
    sole_project_administrator = await _code(accounts.users.disable(as_administrator, ada.id))

    assert by_keeper is ErrorCode.PERMISSION_DENIED
    assert sole_project_administrator is ErrorCode.LAST_PROJECT_ADMINISTRATOR


async def test_accepting_rechecks_what_the_inviter_may_give(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    lea = await invite_and_accept(accounts, ada, "lea.lead")
    await _leads(accounts, admin, project, lea)
    issued = await accounts.invitations.invite(
        principal_of(lea),
        InvitationTerms(
            email=email("pia.person"),
            account_role=AccountRole.MEMBER,
            membership=InvitedMembership(project.id, ProjectRole.CONTRIBUTOR),
        ),
    )
    contributors = await _starter(accounts, admin, project.id, SystemGroup.CONTRIBUTORS)
    await accounts.groups.set_grants(
        admin,
        contributors,
        grants_of(Permission.VIEW, Permission.PROPOSE, Permission.DELETE_PROJECT),
        reason=None,
    )

    with pytest.raises(DmwError) as raised:
        await accounts.invitations.accept(
            issued.acceptance_token, password=PASSWORD, display_name=DisplayName("Pia Person")
        )

    assert raised.value.code is ErrorCode.PERMISSION_DENIED
    assert raised.value.details["reason"] == "inviter_authority"


async def test_switching_on_the_servers_keys_needs_a_reason(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    contributors = await _starter(accounts, admin, project.id, SystemGroup.CONTRIBUTORS)
    keys = grants_of(Permission.VIEW, Permission.PROPOSE, Permission.SERVER_KEYS)

    without = await _code(accounts.groups.set_grants(admin, contributors, keys, reason=None))
    at_creation = await _code(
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
    administrators = await _starter(accounts, admin, project.id, SystemGroup.PROJECT_ADMINISTRATORS)

    code = await _code(accounts.group_members.remove_member(admin, administrators, ada.id))

    assert code is ErrorCode.LAST_PROJECT_ADMINISTRATOR


async def test_the_installation_keeps_an_active_administrator(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    view = await accounts.access_lists.installation_list(admin)
    administrators = next(
        group.group.id for group in view.access.groups if group.system is SystemGroup.ADMINISTRATORS
    )
    ben = await invite_and_accept(accounts, ada, "ben.backup")

    alone = await _code(accounts.group_members.remove_member(admin, administrators, ada.id))
    await accounts.group_members.add_member(admin, administrators, ben.id)
    promoted = await accounts.users.active_principal(ben.id)
    await accounts.group_members.remove_member(admin, administrators, ada.id)
    stepped_down = await accounts.users.active_principal(ada.id)

    assert alone is ErrorCode.LAST_ADMINISTRATOR
    assert promoted is not None
    assert promoted.account_role is AccountRole.ADMINISTRATOR
    assert stepped_down is not None
    assert stepped_down.account_role is AccountRole.MEMBER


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
    stale = await _code(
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

    assert await _may(accounts, emil, Action.READ_PROJECT, letters)
    assert not await _may(accounts, emil, Action.PROPOSE_CHANGE, letters)
    assert not await _may(accounts, emil, Action.READ_PROJECT, register)


async def test_the_access_panel_names_the_group_that_gives_a_permission_and_those_that_would(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    dora = await invite_and_accept(accounts, ada, "dora.contributor", project=project)
    contributors = await _starter(accounts, admin, project.id, SystemGroup.CONTRIBUTORS)
    administrators = await _starter(accounts, admin, project.id, SystemGroup.PROJECT_ADMINISTRATORS)

    view = await accounts.access_lists.person_panel(admin, project.id, dora.id)

    lines = {line.grant: line for line in view.panel.lines}
    propose = lines[Grant(Permission.PROPOSE)]
    release = lines[Grant(Permission.RELEASE)]
    assert propose.decision.allowed
    assert [source.group_id for source in propose.sources] == [contributors]
    assert not release.decision.allowed
    assert administrators in release.with_it


async def test_accepting_an_invitation_puts_the_person_into_the_starter_group_of_its_role(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")

    clara = await invite_and_accept(
        accounts, ada, "clara.reader", project=project, role=ProjectRole.READER
    )

    view = await accounts.access_lists.project_list(admin, project.id)
    readers = next(g for g in view.access.groups if g.system is SystemGroup.READERS)
    assert clara.id in readers.members
    assert await _may(accounts, clara, Action.READ_PROJECT, project)
    assert not await _may(accounts, clara, Action.PROPOSE_CHANGE, project)


async def test_reviewing_needs_curate_for_the_kind_and_view(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    rob = await invite_and_accept(accounts, ada, "rob.reviewer")
    curators = await _starter(accounts, admin, project.id, SystemGroup.CURATORS)
    readers = await _starter(accounts, admin, project.id, SystemGroup.READERS)
    kind = min(TEST_CURATABLE_ITEM_KINDS, key=str)
    item = ItemResource(project_id=project.id, item_kind=kind, item_id=ItemId.generate())

    await accounts.group_members.add_member(admin, curators, rob.id)
    without_view = await accounts.access.can(principal_of(rob), Action.REVIEW_CHANGE, item)
    await accounts.group_members.add_member(admin, readers, rob.id)
    with_view = await accounts.access.can(principal_of(rob), Action.REVIEW_CHANGE, item)

    assert (without_view, with_view) == (False, True)


async def test_the_history_says_what_someone_held_at_a_time(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    pia = await invite_and_accept(accounts, ada, "pia.person")
    contributors = await _starter(accounts, admin, project.id, SystemGroup.CONTRIBUTORS)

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
    contributors = await _starter(accounts, admin, project.id, SystemGroup.CONTRIBUTORS)
    readers = await _starter(accounts, admin, project.id, SystemGroup.READERS)

    for_readers = await accounts.group_members.suggest(admin, readers, "dora", CLIENT_ADDRESS)
    for_contributors = await accounts.group_members.suggest(
        admin, contributors, "dora", CLIENT_ADDRESS
    )
    by_dora = await _code(
        accounts.group_members.suggest(principal_of(dora), readers, "dora", CLIENT_ADDRESS)
    )

    assert [suggestion.user_id for suggestion in for_readers] == [dora.id]
    assert for_contributors == []
    assert by_dora is ErrorCode.PERMISSION_DENIED


async def test_activation_keeps_a_removal_from_an_invitations_group(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    historians = await accounts.groups.create(
        admin,
        GroupName("Fictional historians"),
        project_id=None,
        parent_id=None,
        grants=grants_of(Permission.VIEW),
    )
    issued = await accounts.invitations.invite(
        admin,
        InvitationTerms(
            email=email("pia.person"),
            account_role=AccountRole.MEMBER,
            membership=None,
            groups=frozenset({historians.id}),
        ),
    )
    accepted = await accounts.invitations.accept(
        issued.acceptance_token, password=PASSWORD, display_name=DisplayName("Pia Person")
    )
    await accounts.group_members.remove_member(admin, historians.id, accepted.user.id)

    await accounts.onboarding.join_groups(accepted.user, actor=ada.id)

    view = await accounts.access_lists.installation_list(admin)
    listed = next(group for group in view.access.groups if group.group.id == historians.id)
    assert accepted.user.id not in listed.members


async def test_the_reviewers_of_an_item_are_who_may_review_it_now(
    accounts: AccountsModule,
) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    dora = await invite_and_accept(accounts, ada, "dora.contributor", project=project)
    rob = await invite_and_accept(accounts, ada, "rob.reviewer", project=project)
    curators = await _starter(accounts, admin, project.id, SystemGroup.CURATORS)
    await accounts.group_members.add_member(admin, curators, rob.id)
    kind = min(TEST_CURATABLE_ITEM_KINDS, key=str)

    reviewers = await accounts.access_lists.reviewers(admin, project.id, kind, ItemId.generate())

    ids = {user.id for user in reviewers}
    assert rob.id in ids
    assert dora.id not in ids
