"""Invitations: the state machine, exactly-once acceptance and expiry (FR-ACCESS-1); what an
invitation carries and who may send it (GS-7, invitations from a group). Fictional data only."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AccountRole,
    DisplayName,
    GroupName,
    InvitationPreview,
    InvitationState,
    InvitationTerms,
    InvitedMembership,
    Permission,
    ProjectRole,
    SystemGroup,
)
from dmw.accounts.domain.credentials import SecretToken, TokenPurpose
from dmw.accounts.domain.identifiers import InvitationId
from dmw.accounts.domain.invitations import Invitation
from dmw.accounts.domain.permission_sets import grants_of
from dmw.accounts.persistence.storage import MongoAccountRecords
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.state_machine import IllegalStateTransitionError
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
    from dmw.accounts import AccountsModule, GroupId, IssuedInvitation, User
    from dmw.kernel.config import DmwSettings
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _invite(accounts: AccountsModule, inviter: User, local_part: str) -> IssuedInvitation:
    return await accounts.invitations.invite(
        principal_of(inviter),
        InvitationTerms(email=email(local_part), account_role=AccountRole.MEMBER),
    )


async def test_an_invitation_carrying_a_projects_group_brings_the_project_and_the_group(
    accounts: AccountsModule,
) -> None:
    """GS-7: an invitation carries groups; a project's group carries its project, and
    accepting puts the person in the group."""
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional letters corpus")
    readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)
    issued = await accounts.invitations.invite(
        principal_of(administrator),
        InvitationTerms(
            email=email("bea.reader"),
            account_role=AccountRole.MEMBER,
            groups=frozenset({readers}),
        ),
    )

    accepted = await accounts.invitations.accept(
        issued.acceptance_token, password=PASSWORD, display_name=DisplayName("Bea Reader")
    )

    assert accepted.user.email == email("bea.reader")
    assert accepted.membership is not None
    assert accepted.membership.project_id == project.id
    view = await accounts.access_lists.project_list(principal_of(administrator), project.id)
    (listed,) = (group for group in view.access.groups if group.group.id == readers)
    assert listed.members == frozenset({accepted.user.id})
    (kept,) = await accounts.invitations.list_invitations(principal_of(administrator), None)
    offer = kept.offer
    assert offer.invitation.stored_state is InvitationState.ACCEPTED
    assert offer.invitation.accepted_user_id == accepted.user.id
    assert offer.project_name == "Fictional letters corpus"


async def test_an_invitation_carries_the_groups_of_one_project_at_most(
    accounts: AccountsModule,
) -> None:
    """GS-7: a project's group carries its project, so groups of two projects are refused."""
    administrator = await set_up_administrator(accounts)
    letters = await create_project(accounts, administrator, "Fictional letters")
    ledgers = await create_project(accounts, administrator, "Fictional ledgers")
    groups = frozenset(
        {
            await project_group(accounts, administrator, letters.id, SystemGroup.READERS),
            await project_group(accounts, administrator, ledgers.id, SystemGroup.READERS),
        }
    )

    with pytest.raises(DmwError) as raised:
        await accounts.invitations.invite(
            principal_of(administrator),
            InvitationTerms(
                email=email("two.projects"), account_role=AccountRole.MEMBER, groups=groups
            ),
        )

    assert raised.value.code is ErrorCode.INVALID_VALUE
    assert raised.value.details["rule"] == "one_project"
    assert await accounts.invitations.list_invitations(principal_of(administrator), None) == []


async def test_two_concurrent_acceptances_create_exactly_one_account(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    issued = await _invite(accounts, administrator, "cem.contributor")

    outcomes = await asyncio.gather(
        *(
            accounts.invitations.accept(
                issued.acceptance_token,
                password=PASSWORD,
                display_name=DisplayName(f"Cem Contributor {attempt}"),
            )
            for attempt in range(2)
        ),
        return_exceptions=True,
    )

    winners = [outcome for outcome in outcomes if not isinstance(outcome, BaseException)]
    losers = [outcome for outcome in outcomes if isinstance(outcome, BaseException)]
    assert len(winners) == 1
    assert len(losers) == 1
    assert isinstance(losers[0], IllegalStateTransitionError)
    assert losers[0].details["state"] == InvitationState.ACCEPTED.value
    accounts_with_email = [
        user
        for user in await accounts.users.list_users(principal_of(administrator))
        if user.email == email("cem.contributor")
    ]
    assert len(accounts_with_email) == 1


async def test_expired_invitation_cannot_be_accepted_but_can_be_replaced(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    administrator = await set_up_administrator(accounts)
    expired = await _invite(accounts, administrator, "dan.late")
    clock.advance(timedelta(hours=accounts.settings.invitation_lifetime_hours))

    with pytest.raises(IllegalStateTransitionError) as raised:
        await accounts.invitations.accept(
            expired.acceptance_token, password=PASSWORD, display_name=DisplayName("Dan Late")
        )
    assert raised.value.details["state"] == InvitationState.EXPIRED.value

    replacement = await _invite(accounts, administrator, "dan.late")
    accepted = await accounts.invitations.accept(
        replacement.acceptance_token, password=PASSWORD, display_name=DisplayName("Dan Late")
    )
    assert accepted.user.email == email("dan.late")


async def test_revoked_invitation_cannot_be_accepted_or_revoked_again(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    issued = await _invite(accounts, administrator, "eve.revoked")

    revoked = await accounts.invitations.revoke(principal_of(administrator), issued.invitation.id)

    assert revoked.stored_state is InvitationState.REVOKED
    with pytest.raises(IllegalStateTransitionError):
        await accounts.invitations.accept(
            issued.acceptance_token, password=PASSWORD, display_name=DisplayName("Eve Revoked")
        )
    with pytest.raises(IllegalStateTransitionError):
        await accounts.invitations.revoke(principal_of(administrator), issued.invitation.id)


async def test_one_pending_invitation_per_email_and_none_for_an_existing_account(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    await _invite(accounts, administrator, "fay.twice")
    await invite_and_accept(accounts, administrator, "gus.member")

    for local_part, resource_kind in (("fay.twice", "invitation"), ("gus.member", "account")):
        with pytest.raises(DmwError) as raised:
            await _invite(accounts, administrator, local_part)
        assert raised.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
        assert raised.value.details["resource_kind"] == resource_kind


async def test_project_administrators_invite_only_members_into_their_own_project(
    accounts: AccountsModule,
) -> None:
    """GS-7: a project's groups need managing its people; inviting into no project, an
    administrator or into an installation group needs managing accounts."""
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional diaries")
    other_project = await create_project(accounts, administrator, "Fictional ledgers")
    project_administrator = await invite_and_accept(
        accounts, administrator, "hal.lead", project=project, role=ProjectRole.PROJECT_ADMINISTRATOR
    )
    lead = principal_of(project_administrator)
    contributors = await project_group(
        accounts, administrator, project.id, SystemGroup.CONTRIBUTORS
    )
    elsewhere = await project_group(accounts, administrator, other_project.id, SystemGroup.READERS)
    staff = await accounts.groups.create(
        principal_of(administrator),
        GroupName("Fictional staff"),
        project_id=None,
        parent_id=None,
        grants=frozenset(),
    )

    await accounts.invitations.invite(
        lead,
        InvitationTerms(
            email=email("ida.new"),
            account_role=AccountRole.MEMBER,
            groups=frozenset({contributors}),
        ),
    )
    forbidden_terms = [
        InvitationTerms(email=email("jo.new"), account_role=AccountRole.MEMBER),
        InvitationTerms(
            email=email("jo.new"),
            account_role=AccountRole.ADMINISTRATOR,
            groups=frozenset({contributors}),
        ),
        InvitationTerms(
            email=email("jo.new"),
            account_role=AccountRole.MEMBER,
            groups=frozenset({elsewhere}),
        ),
        InvitationTerms(
            email=email("jo.new"),
            account_role=AccountRole.MEMBER,
            groups=frozenset({contributors, staff.id}),
        ),
    ]
    for terms in forbidden_terms:
        with pytest.raises(DmwError) as raised:
            await accounts.invitations.invite(lead, terms)
        assert raised.value.code is ErrorCode.PERMISSION_DENIED


async def test_a_projects_list_holds_its_open_invitations_and_which_its_reader_may_revoke(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    """List and revoke invitations, by project: whoever manages a project's people sees the
    invitations still open into it, never a finished one, one into another project or one into
    none; one that also carries an installation group needs managing accounts to revoke (GS-7)."""
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional diaries")
    other = await create_project(accounts, administrator, "Fictional ledgers")
    lead = principal_of(
        await invite_and_accept(
            accounts,
            administrator,
            "hal.lead",
            project=project,
            role=ProjectRole.PROJECT_ADMINISTRATOR,
        )
    )
    contributor = await invite_and_accept(accounts, administrator, "cem.member", project=project)
    readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)
    elsewhere = await project_group(accounts, administrator, other.id, SystemGroup.READERS)
    staff = await accounts.groups.create(
        principal_of(administrator),
        GroupName("Fictional staff"),
        project_id=None,
        parent_id=None,
        grants=frozenset(),
    )

    async def invited(local_part: str, *groups: GroupId) -> InvitationId:
        terms = InvitationTerms(
            email=email(local_part), account_role=AccountRole.MEMBER, groups=frozenset(groups)
        )
        issued = await accounts.invitations.invite(principal_of(administrator), terms)
        return issued.invitation.id

    async def listed_to_the_lead() -> dict[str, bool]:
        listed = await accounts.invitations.list_invitations(lead, project.id)
        return {str(row.offer.invitation.email): row.revocable for row in listed}

    await invited("too.late", readers)
    clock.advance(timedelta(hours=accounts.settings.invitation_lifetime_hours))
    await accounts.invitations.revoke(lead, await invited("called.off", readers))
    await invited("into.another", elsewhere)
    await invited("into.none")
    opened = await invited("ida.open", readers)
    with_staff = await invited("sam.staff", readers, staff.id)

    assert await listed_to_the_lead() == {
        str(email("ida.open")): True,
        str(email("sam.staff")): False,
    }
    with pytest.raises(DmwError) as refused:
        await accounts.invitations.revoke(lead, with_staff)
    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    await accounts.invitations.revoke(lead, opened)
    assert await listed_to_the_lead() == {str(email("sam.staff")): False}
    for reader, project_id in (
        (principal_of(contributor), project.id),
        (lead, other.id),
        (lead, None),
    ):
        with pytest.raises(DmwError) as hidden:
            await accounts.invitations.list_invitations(reader, project_id)
        assert hidden.value.code is ErrorCode.PERMISSION_DENIED
    everything = await accounts.invitations.list_invitations(principal_of(administrator), None)
    assert len(everything) == 8, "the installation's list keeps every invitation in any state"
    assert {str(row.offer.invitation.email) for row in everything if row.revocable} == {
        str(email(open_one)) for open_one in ("into.another", "into.none", "sam.staff")
    }


async def test_the_invitation_form_offers_only_the_groups_the_inviter_may_manage(
    accounts: AccountsModule,
) -> None:
    """GS-7: whoever may manage a group, and give what it gives, may invite into it; GS-3:
    managing a group needs it strictly below one's highest group in the list; GS-4: giving a
    permission needs holding it. Everyone and the Administrators are no invitation's to give
    (every account; the account role)."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional charters")
    coordinators = await accounts.groups.create(
        admin,
        GroupName("Fictional coordinators"),
        project_id=project.id,
        parent_id=None,
        grants=grants_of(Permission.VIEW, Permission.SEE_OTHERS_RUNS, Permission.MANAGE_PEOPLE),
    )
    staff = await accounts.groups.create(
        admin, GroupName("Fictional staff"), project_id=None, parent_id=None, grants=frozenset()
    )
    starter = {
        system: await project_group(accounts, administrator, project.id, system)
        for system in (
            SystemGroup.PROJECT_ADMINISTRATORS,
            SystemGroup.CURATORS,
            SystemGroup.CONTRIBUTORS,
            SystemGroup.READERS,
        )
    }
    listed = await accounts.access_lists.project_list(admin, project.id)
    await accounts.group_lists.reorder(
        admin,
        project.id,
        (
            starter[SystemGroup.PROJECT_ADMINISTRATORS],
            starter[SystemGroup.CURATORS],
            coordinators.id,
            starter[SystemGroup.CONTRIBUTORS],
            starter[SystemGroup.READERS],
        ),
        revision=listed.access.revision,
    )
    mia = await invite_and_accept(accounts, administrator, "mia.coordinator")
    await accounts.group_members.add_member(admin, coordinators.id, mia.id)

    by_mia = await accounts.invitations.offerable_groups(principal_of(mia), project.id)
    into_no_project = await accounts.invitations.offerable_groups(admin, None)

    # Contributors is below Mia's group but gives Propose, which Mia does not hold: an
    # invitation or a join link into it would be refused, so it is not offered either.
    assert {group.id for group in by_mia} == {starter[SystemGroup.READERS]}, (
        "only the groups below Mia's highest group whose permissions Mia may give"
    )
    offered = {group.id for group in into_no_project}
    assert staff.id in offered
    view = await accounts.access_lists.installation_list(admin)
    implicit = {
        group.group.id
        for group in view.access.groups
        if group.system in {SystemGroup.ADMINISTRATORS, SystemGroup.EVERYONE}
    }
    assert len(implicit) == 2
    assert not offered & implicit
    with pytest.raises(DmwError) as without_project:
        await accounts.invitations.offerable_groups(principal_of(mia), None)
    assert without_project.value.code is ErrorCode.PERMISSION_DENIED


async def test_someone_who_may_give_no_group_is_told_who_may_add_people(
    accounts: AccountsModule,
) -> None:
    """Walk 6 of 17 Nov: Add people told Selma there was no group she may give and named nobody.
    She manages people, but her group is last in the list, so she may give none; who may add
    people is whoever else may put a newcomer into one of the project's groups, its own people
    before the installation's administrators, as a refusal names who can add you."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    project = await create_project(accounts, administrator, "Fictional charters")
    leads = await accounts.groups.create(
        admin,
        GroupName("Fictional seminar leads"),
        project_id=project.id,
        parent_id=None,
        grants=grants_of(Permission.VIEW, Permission.MANAGE_PEOPLE),
    )
    selma = await invite_and_accept(accounts, administrator, "selma.seminar")
    await accounts.group_members.add_member(admin, leads.id, selma.id)
    bruno = await invite_and_accept(
        accounts,
        administrator,
        "bruno.lead",
        project=project,
        role=ProjectRole.PROJECT_ADMINISTRATOR,
    )
    await invite_and_accept(accounts, administrator, "clara.reader", project=project)

    assert await accounts.invitations.offerable_groups(principal_of(selma), project.id) == []
    assert await accounts.invitations.givers(principal_of(selma), project.id) == ["Bruno Lead"]
    assert await accounts.invitations.givers(principal_of(bruno), project.id) == ["Ada Admin"]


async def test_a_stored_invitation_with_a_role_joins_that_roles_starter_group(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> None:
    """An invitation made before invitations carried groups names a project and a role; it is
    stored, never rewritten (server-db-permanent), and accepting it joins the project's
    starter group of that role (GS-5, GS-7)."""
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional older invitations")
    token = SecretToken.issue(TokenPurpose.INVITATION)
    now = clock.now()
    stored = Invitation(
        id=InvitationId.generate(),
        email=email("old.reader"),
        account_role=AccountRole.MEMBER,
        membership=InvitedMembership(project.id, ProjectRole.READER),
        group_ids=frozenset(),
        approves_account=False,
        stored_state=InvitationState.PENDING,
        invited_by=administrator.id,
        invited_at=now,
        expires_at=now + timedelta(days=7),
        finished_at=None,
        accepted_user_id=None,
    )
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        assert await MongoAccountRecords(connection).invitations.insert(stored, token.digest())
    # Its link and the listing name the starter group it brings, as they name a group carried
    # (54e48bc01).
    preview = await accounts.invitations.preview(token)
    assert isinstance(preview, InvitationPreview)
    assert preview.joins == ("Readers",)
    (pending,) = await accounts.invitations.list_invitations(
        principal_of(administrator), project.id
    )
    assert pending.offer.group_names == ("Readers",)

    accepted = await accounts.invitations.accept(
        token, password=PASSWORD, display_name=DisplayName("Old Reader")
    )

    readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)
    view = await accounts.access_lists.project_list(principal_of(administrator), project.id)
    (listed,) = (group for group in view.access.groups if group.group.id == readers)
    assert accepted.user.id in listed.members
    contributors = next(
        group for group in view.access.groups if group.system is SystemGroup.CONTRIBUTORS
    )
    assert accepted.user.id not in contributors.members
