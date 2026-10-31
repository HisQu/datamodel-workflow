"""Installation approval cannot be bypassed by a project invitation. Fictional data only."""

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
    InvitedMembership,
    PasswordCredentials,
    ProjectRole,
    SecretToken,
    SessionTransport,
)
from dmw.accounts.domain.users import ACCOUNT_STATE_MACHINE, AccountEvent
from dmw.kernel.errors import DmwError, ErrorCode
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
    set_up_administrator,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import AccountsModule, User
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


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_invitation_requires_own_signup_verification_and_installation_approval(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional approval")
    lead = await invite_and_accept(
        accounts,
        administrator,
        "project.lead",
        project=project,
        role=ProjectRole.PROJECT_ADMINISTRATOR,
    )
    issued = await accounts.invitations.invite(
        principal_of(lead),
        InvitationTerms(
            email=email("invited.person"),
            account_role=AccountRole.MEMBER,
            membership=InvitedMembership(project.id, ProjectRole.CONTRIBUTOR),
        ),
    )
    assert not any(
        user.email == email("invited.person")
        for user in await accounts.users.list_users(principal_of(administrator))
    )
    accepted = await accounts.invitations.accept(
        issued.acceptance_token, password=PASSWORD, display_name=DisplayName("Invited Person")
    )
    assert accepted.user.state is AccountState.PENDING_VERIFICATION
    verified = await accounts.registration.confirm_verification(
        token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
    )
    assert verified.state is AccountState.PENDING_APPROVAL
    for transport in SessionTransport:
        with pytest.raises(DmwError) as pending:
            await accounts.sessions.log_in_with_password(
                PasswordCredentials(email=verified.email, password=PASSWORD),
                transport,
                client_address=CLIENT_ADDRESS,
            )
        assert pending.value.code is ErrorCode.ACCOUNT_PENDING
    for operation in [accounts.users.approve, accounts.users.reject]:
        with pytest.raises(DmwError) as denied:
            await operation(principal_of(lead), verified.id)
        assert denied.value.code is ErrorCode.PERMISSION_DENIED
    with pytest.raises(DmwError):
        await accounts.users.set_notification_preference(principal_of(lead), enabled=True)
    approved = await accounts.users.approve(principal_of(administrator), verified.id)
    await accounts.sessions.log_in_with_password(
        PasswordCredentials(email=approved.email, password=PASSWORD),
        SessionTransport.BEARER,
        client_address=CLIENT_ADDRESS,
    )
    assert accepted.membership is not None


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_approval_none_also_applies_to_verified_invitations_without_review_mail(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with open_test_accounts(
        tmp_path,
        clock,
        extra_configuration='[accounts.sign_up]\napproval = "none"\nnotify_administrators = true',
    ) as accounts:
        administrator = await set_up_administrator(accounts)
        await accounts.users.set_notification_preference(principal_of(administrator), enabled=True)
        project = await create_project(accounts, administrator, "Fictional open project")
        # A project administrator's invitation: an administrator's would need no approval
        # anyway (F133, PP-D1).
        lead = await invite_and_accept(
            accounts,
            administrator,
            "open.lead",
            project=project,
            role=ProjectRole.PROJECT_ADMINISTRATOR,
        )
        issued = await accounts.invitations.invite(
            principal_of(lead),
            InvitationTerms(
                email=email("open.invitee"),
                account_role=AccountRole.MEMBER,
                membership=InvitedMembership(project.id, ProjectRole.CONTRIBUTOR),
            ),
        )
        accepted = await accounts.invitations.accept(
            issued.acceptance_token, password=PASSWORD, display_name=DisplayName("Open Invitee")
        )
        assert accepted.user.state is AccountState.PENDING_VERIFICATION
        # Where nobody needs approval, the listing doesn't say this one does (F133, M-7).
        offers = await accounts.invitations.offers_accepted_by(
            principal_of(administrator), [accepted.user.id]
        )
        assert not offers[accepted.user.id].needs_approval
        verified = await accounts.registration.confirm_verification(
            token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        )
        assert verified.state is AccountState.ACTIVE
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
                    membership=None,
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
