"""Invitations: the state machine, exactly-once acceptance and expiry (FR-ACCESS-1)."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AccountRole,
    DisplayName,
    InvitationState,
    InvitationTerms,
    InvitedMembership,
    ProjectRole,
    SystemGroup,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.state_machine import IllegalStateTransitionError
from tests.accounts.support import (
    PASSWORD,
    create_project,
    email,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule, IssuedInvitation, User
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _invite(accounts: AccountsModule, inviter: User, local_part: str) -> IssuedInvitation:
    return await accounts.invitations.invite(
        principal_of(inviter),
        InvitationTerms(email=email(local_part), account_role=AccountRole.MEMBER, membership=None),
    )


async def test_accepting_creates_the_account_in_the_starter_group_of_its_role(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional letters corpus")
    issued = await accounts.invitations.invite(
        principal_of(administrator),
        InvitationTerms(
            email=email("bea.reader"),
            account_role=AccountRole.MEMBER,
            membership=InvitedMembership(project.id, ProjectRole.READER),
        ),
    )

    accepted = await accounts.invitations.accept(
        issued.acceptance_token, password=PASSWORD, display_name=DisplayName("Bea Reader")
    )

    assert accepted.user.email == email("bea.reader")
    assert accepted.membership is not None
    assert accepted.membership.role is ProjectRole.READER
    view = await accounts.access_lists.project_list(principal_of(administrator), project.id)
    (readers,) = (group for group in view.access.groups if group.system is SystemGroup.READERS)
    assert accepted.user.id in readers.members
    (offer,) = await accounts.invitations.list_invitations(principal_of(administrator), project.id)
    assert offer.invitation.stored_state is InvitationState.ACCEPTED
    assert offer.invitation.accepted_user_id == accepted.user.id
    assert offer.project_name == "Fictional letters corpus"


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
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional diaries")
    other_project = await create_project(accounts, administrator, "Fictional ledgers")
    project_administrator = await invite_and_accept(
        accounts, administrator, "hal.lead", project=project, role=ProjectRole.PROJECT_ADMINISTRATOR
    )
    lead = principal_of(project_administrator)

    await accounts.invitations.invite(
        lead,
        InvitationTerms(
            email=email("ida.new"),
            account_role=AccountRole.MEMBER,
            membership=InvitedMembership(project.id, ProjectRole.CONTRIBUTOR),
        ),
    )
    forbidden_terms = [
        InvitationTerms(email=email("jo.new"), account_role=AccountRole.MEMBER, membership=None),
        InvitationTerms(
            email=email("jo.new"),
            account_role=AccountRole.ADMINISTRATOR,
            membership=InvitedMembership(project.id, ProjectRole.READER),
        ),
        InvitationTerms(
            email=email("jo.new"),
            account_role=AccountRole.MEMBER,
            membership=InvitedMembership(other_project.id, ProjectRole.READER),
        ),
    ]
    for terms in forbidden_terms:
        with pytest.raises(DmwError) as raised:
            await accounts.invitations.invite(lead, terms)
        assert raised.value.code is ErrorCode.PERMISSION_DENIED
