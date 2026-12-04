"""Sign-ups wait for the installation's approval; an invited account waits for nobody (GS-7,
PD-1). Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

import pytest

from dmw.accounts import (
    AccountRole,
    AccountState,
    DisplayName,
    EmailTemplate,
    InvitationTerms,
    PasswordCredentials,
    ProjectRole,
    SecretToken,
    SessionTransport,
    SystemGroup,
)
from dmw.accounts.domain.users import ACCOUNT_STATE_MACHINE, AccountEvent
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.accounts.signup_support import last_email, register, sent_emails, token_in
from tests.accounts.support import (
    CLIENT_ADDRESS,
    PASSWORD,
    DeliveringEmailSender,
    create_project,
    email,
    invite_and_accept,
    open_test_accounts,
    principal_of,
    project_group,
    set_up_administrator,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import AccountsModule, IssuedInvitation, User
    from dmw.kernel.ids import ProjectId
    from tests.accounts.support import ControlledClock


def test_account_state_machine_requires_verification_before_approval() -> None:
    assert (
        ACCOUNT_STATE_MACHINE.apply(AccountState.PENDING_VERIFICATION, AccountEvent.VERIFY_EMAIL)
        is AccountState.PENDING_APPROVAL
    )
    assert (
        ACCOUNT_STATE_MACHINE.apply(AccountState.PENDING_APPROVAL, AccountEvent.APPROVE)
        is AccountState.ACTIVE
    )
    for state in [
        AccountState.PENDING_VERIFICATION,
        AccountState.ACTIVE,
        AccountState.REJECTED,
        AccountState.DISABLED,
    ]:
        with pytest.raises(DmwError):
            ACCOUNT_STATE_MACHINE.apply(state, AccountEvent.APPROVE)
    assert (
        ACCOUNT_STATE_MACHINE.apply(
            AccountState.PENDING_VERIFICATION, AccountEvent.APPROVE_UNVERIFIED
        )
        is AccountState.ACTIVE
    )
    for state in [
        AccountState.PENDING_APPROVAL,
        AccountState.ACTIVE,
        AccountState.REJECTED,
        AccountState.DISABLED,
    ]:
        with pytest.raises(DmwError):
            ACCOUNT_STATE_MACHINE.apply(state, AccountEvent.APPROVE_UNVERIFIED)
    assert (
        ACCOUNT_STATE_MACHINE.apply(AccountState.PENDING_APPROVAL, AccountEvent.REJECT)
        is AccountState.REJECTED
    )
    assert (
        ACCOUNT_STATE_MACHINE.apply(
            AccountState.PENDING_VERIFICATION, AccountEvent.VERIFY_EMAIL_OPEN
        )
        is AccountState.ACTIVE
    )


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_sign_up_notifies_only_opted_in_active_administrators_and_records_decisions(
    tmp_path: Path,
    clock: ControlledClock,
) -> None:
    async with open_test_accounts(
        tmp_path, clock, extra_configuration="[accounts.sign_up]\nnotify_administrators = true"
    ) as accounts:
        administrator = await set_up_administrator(accounts)
        principal = principal_of(administrator)
        assert not await accounts.users.notification_preference(principal)
        await register(accounts, email("quiet"))
        assert not [
            mail
            for mail in await sent_emails(accounts)
            if mail.template is EmailTemplate.SIGN_UP_REVIEW
        ]
        await accounts.users.set_notification_preference(principal, enabled=True)
        await register(accounts, email("new.person"), name="New <Person>")
        review = await last_email(accounts, EmailTemplate.SIGN_UP_REVIEW)
        assert review.to == administrator.email.normalised
        assert review.link == "https://dmw.example.invalid/administration/accounts"
        assert "new.person@example.org" in review.text
        assert "New <Person>" in review.text
        assert "New &lt;Person&gt;" in review.html
        assert "dmwv_" not in review.text
        verified = await accounts.registration.confirm_verification(
            token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        )
        rejected = await accounts.users.reject(principal, verified.id)
        assert rejected.state is AccountState.REJECTED
        assert (
            await last_email(accounts, EmailTemplate.ACCOUNT_REJECTED)
        ).to == verified.email.normalised
        with pytest.raises(DmwError):
            await accounts.users.approve(principal, rejected.id)
        history = [
            event
            for event in await accounts.permission_history.account_history(principal)
            if event.user_id == verified.id
        ]
        assert [(event.previous_state, event.state) for event in history] == [
            (None, AccountState.PENDING_VERIFICATION),
            (AccountState.PENDING_VERIFICATION, AccountState.PENDING_APPROVAL),
            (AccountState.PENDING_APPROVAL, AccountState.REJECTED),
        ]
        assert history[-1].actor == administrator.id
        await accounts.users.set_notification_preference(principal, enabled=False)
        count = len(await sent_emails(accounts))
        await register(accounts, email("quiet.again"))
        assert len(await sent_emails(accounts)) == count + 1


async def _invite_into_contributors(
    accounts: AccountsModule, lead: User, project_id: ProjectId, local_part: str
) -> IssuedInvitation:
    """`lead`, a project administrator, invites carrying the project's Contributors (GS-7)."""
    contributors = await project_group(accounts, lead, project_id, SystemGroup.CONTRIBUTORS)
    return await accounts.invitations.invite(
        principal_of(lead),
        InvitationTerms(
            email=email(local_part),
            account_role=AccountRole.MEMBER,
            groups=frozenset({contributors}),
        ),
    )


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_project_administrators_invitation_is_active_at_acceptance_where_no_mail_is_sent(
    accounts: AccountsModule,
) -> None:
    """GS-7 (Johannes, 1 Nov: "they won't need approval obviously, if they were invited"): an
    invited account waits for no administrator. Where the server sends no mail, the inviter
    vouches for the address and accepting activates it (PP-D2)."""
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional approval")
    lead = await invite_and_accept(
        accounts,
        administrator,
        "project.lead",
        project=project,
        role=ProjectRole.PROJECT_ADMINISTRATOR,
    )
    issued = await _invite_into_contributors(accounts, lead, project.id, "invited.person")
    assert not any(
        user.email == email("invited.person")
        for user in await accounts.users.list_users(principal_of(administrator))
    ), "no account before the invitation is accepted"

    accepted = await accounts.invitations.accept(
        issued.acceptance_token, password=PASSWORD, display_name=DisplayName("Invited Person")
    )

    assert accepted.user.state is AccountState.ACTIVE
    assert await accounts.users.list_pending(principal_of(administrator)) == []
    await accounts.sessions.log_in_with_password(
        PasswordCredentials(email=accepted.user.email, password=PASSWORD),
        SessionTransport.BEARER,
        client_address=CLIENT_ADDRESS,
    )
    # Approving and rejecting sign-ups stay the installation's administrators' (FR-ACCESS-1).
    signed_up = await _registered_unverified(accounts, administrator)
    for operation in [accounts.users.approve, accounts.users.reject]:
        with pytest.raises(DmwError) as denied:
            await operation(principal_of(lead), signed_up.id)
        assert denied.value.code is ErrorCode.PERMISSION_DENIED


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_with_mail_a_project_administrators_invitation_is_active_at_email_confirmation(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """GS-7: where the server sends mail, confirming the email is all an invited account waits
    for, even where sign-ups need an administrator's approval; nobody is asked to review it."""
    async with open_test_accounts(
        tmp_path,
        clock,
        email_sender=DeliveringEmailSender(),
        extra_configuration=(
            '[accounts.sign_up]\napproval = "required"\nnotify_administrators = true'
        ),
    ) as accounts:
        administrator = await set_up_administrator(accounts)
        await accounts.users.set_notification_preference(principal_of(administrator), enabled=True)
        project = await create_project(accounts, administrator, "Fictional reviewed project")
        lead = await invite_and_accept(
            accounts,
            administrator,
            "mailed.lead",
            project=project,
            role=ProjectRole.PROJECT_ADMINISTRATOR,
        )
        issued = await _invite_into_contributors(accounts, lead, project.id, "mailed.invitee")

        accepted = await accounts.invitations.accept(
            issued.acceptance_token, password=PASSWORD, display_name=DisplayName("Mailed Invitee")
        )
        assert accepted.user.state is AccountState.PENDING_VERIFICATION
        verified = await accounts.registration.confirm_verification(
            token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        )

        assert verified.state is AccountState.ACTIVE
        assert await accounts.users.list_pending(principal_of(administrator)) == []
        assert not [
            mail
            for mail in await sent_emails(accounts)
            if mail.template is EmailTemplate.SIGN_UP_REVIEW
        ]


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_review_mail_reaches_every_opted_in_active_administrator(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with open_test_accounts(
        tmp_path, clock, extra_configuration="[accounts.sign_up]\nnotify_administrators = true"
    ) as accounts:
        administrator = await set_up_administrator(accounts)
        principal = principal_of(administrator)
        await accounts.users.set_notification_preference(principal, enabled=True)
        expected = {administrator.email.normalised}
        for local_part, opted_in, disabled in [
            ("second.admin", True, False),
            ("quiet.admin", False, False),
            ("disabled.admin", True, True),
        ]:
            issued = await accounts.invitations.invite(
                principal,
                InvitationTerms(
                    email=email(local_part),
                    account_role=AccountRole.ADMINISTRATOR,
                ),
            )
            accepted = await accounts.invitations.accept(
                issued.acceptance_token,
                password=PASSWORD,
                display_name=DisplayName("Fictional Admin"),
            )
            # An administrator's invitation where no mail is sent: active at once (F133).
            user = accepted.user
            await accounts.users.set_notification_preference(principal_of(user), enabled=opted_in)
            if disabled:
                await accounts.users.disable(principal, user.id)
            elif opted_in:
                expected.add(user.email.normalised)
        before = len(await sent_emails(accounts))
        await register(accounts, email("notify.everyone"))
        reviews = [
            mail
            for mail in (await sent_emails(accounts))[before:]
            if mail.template is EmailTemplate.SIGN_UP_REVIEW
        ]
        assert {mail.to for mail in reviews} == expected


async def _registered_unverified(accounts: AccountsModule, administrator: User) -> User:
    """Someone who signed up and hasn't confirmed the email (an administrator's invitation
    would need no approval, F133)."""
    await register(accounts, email("unverified.person"), name="Unverified Person")
    (user,) = [
        user
        for user in await accounts.users.list_pending(principal_of(administrator))
        if user.email == email("unverified.person")
    ]
    assert user.state is AccountState.PENDING_VERIFICATION
    return user


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_without_mail_an_administrator_approves_an_unverified_account(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with open_test_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        principal = principal_of(administrator)
        invited = await _registered_unverified(accounts, administrator)
        assert invited in await accounts.users.list_pending(principal)
        approved = await accounts.users.approve(principal, invited.id)
        assert approved.state is AccountState.ACTIVE
        await accounts.sessions.log_in_with_password(
            PasswordCredentials(email=approved.email, password=PASSWORD),
            SessionTransport.BEARER,
            client_address=CLIENT_ADDRESS,
        )
        history = [
            event
            for event in await accounts.permission_history.account_history(principal)
            if event.user_id == invited.id
        ]
        assert (history[-1].previous_state, history[-1].state) == (
            AccountState.PENDING_VERIFICATION,
            AccountState.ACTIVE,
        )
        assert history[-1].actor == administrator.id


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_with_mail_an_unverified_account_must_verify_before_approval(
    tmp_path: Path, clock: ControlledClock
) -> None:
    sender = DeliveringEmailSender()
    async with open_test_accounts(tmp_path, clock, email_sender=sender) as accounts:
        administrator = await set_up_administrator(accounts)
        principal = principal_of(administrator)
        invited = await _registered_unverified(accounts, administrator)
        with pytest.raises(DmwError) as refused:
            await accounts.users.approve(principal, invited.id)
        assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
        await accounts.email_outbox.wait_until_sent()
        link = next(
            mail.link
            for mail in sender.recorded
            if mail.template is EmailTemplate.EMAIL_VERIFICATION
        )
        verified = await accounts.registration.confirm_verification(
            SecretToken(parse_qs(urlsplit(link).query)["token"][0])
        )
        approved = await accounts.users.approve(principal, verified.id)
        assert approved.state is AccountState.ACTIVE
