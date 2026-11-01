"""Invitations and accounts under groups as permission sets (permissions revision 3; accepted
by Johannes on 1 Nov 2026): who may invite whom, accepting with the inviter's rights now, joining
at acceptance and keeping removals at activation, and the installation's Administrators kept
active through disabling and removal. Fictional people only; a disposable database."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AccountRole,
    Action,
    DisplayName,
    GroupName,
    ProjectRole,
)
from dmw.accounts.domain.invitations import InvitationTerms, InvitedMembership
from dmw.accounts.domain.permission_sets import Permission, SystemGroup, grants_of
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.permission_groups.support import leads, may, refusal_code
from tests.accounts.support import (
    PASSWORD,
    create_project,
    email,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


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

    code = await refusal_code(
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

    by_keeper = await refusal_code(accounts.users.disable(principal_of(kim), ada.id))
    # Sessions read the account's role anew; ben's record from before still says member.
    as_administrator = await accounts.users.active_principal(ben.id)
    assert as_administrator is not None
    sole_project_administrator = await refusal_code(
        accounts.users.disable(as_administrator, ada.id)
    )

    assert by_keeper is ErrorCode.PERMISSION_DENIED
    assert sole_project_administrator is ErrorCode.LAST_PROJECT_ADMINISTRATOR


async def test_accepting_rechecks_what_the_inviter_may_give(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    project = await create_project(accounts, ada, "Fictional letters")
    lea = await invite_and_accept(accounts, ada, "lea.lead")
    await leads(accounts, admin, project, lea)
    issued = await accounts.invitations.invite(
        principal_of(lea),
        InvitationTerms(
            email=email("pia.person"),
            account_role=AccountRole.MEMBER,
            membership=InvitedMembership(project.id, ProjectRole.CONTRIBUTOR),
        ),
    )
    contributors = await project_group(accounts, ada, project.id, SystemGroup.CONTRIBUTORS)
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


async def test_the_installation_keeps_an_active_administrator(accounts: AccountsModule) -> None:
    ada = await set_up_administrator(accounts)
    admin = principal_of(ada)
    view = await accounts.access_lists.installation_list(admin)
    administrators = next(
        group.group.id for group in view.access.groups if group.system is SystemGroup.ADMINISTRATORS
    )
    ben = await invite_and_accept(accounts, ada, "ben.backup")

    alone = await refusal_code(accounts.group_members.remove_member(admin, administrators, ada.id))
    await accounts.group_members.add_member(admin, administrators, ben.id)
    promoted = await accounts.users.active_principal(ben.id)
    await accounts.group_members.remove_member(admin, administrators, ada.id)
    stepped_down = await accounts.users.active_principal(ada.id)

    assert alone is ErrorCode.LAST_ADMINISTRATOR
    assert promoted is not None
    assert promoted.account_role is AccountRole.ADMINISTRATOR
    assert stepped_down is not None
    assert stepped_down.account_role is AccountRole.MEMBER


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
    assert await may(accounts, clara, Action.READ_PROJECT, project)
    assert not await may(accounts, clara, Action.PROPOSE_CHANGE, project)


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
