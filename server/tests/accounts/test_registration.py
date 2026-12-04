"""Self-registration, verification, approval and password reset (Q-36), against MongoDB."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from dmw.accounts import (
    AccountState,
    ConnectorDeviceState,
    EmailTemplate,
    Password,
    PasswordCredentials,
    SessionTransport,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.accounts.signup_support import (
    last_email,
    register,
    sent_emails,
    signup_accounts,
    token_in,
)
from tests.accounts.support import (
    CLIENT_ADDRESS,
    PASSWORD,
    email,
    log_in,
    principal_of,
    set_up_administrator,
)
from tests.accounts.test_connectors import _paired

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import AccountsModule, EmailAddress
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

NEW_PASSWORD = Password("a different fictional passphrase")


async def _log_in(accounts: AccountsModule, address: EmailAddress, password: Password) -> None:
    await accounts.sessions.log_in_with_password(
        PasswordCredentials(email=address, password=password),
        SessionTransport.BEARER,
        client_address=CLIENT_ADDRESS,
    )


async def _login_error(
    accounts: AccountsModule, address: EmailAddress, password: Password = PASSWORD
) -> DmwError:
    with pytest.raises(DmwError) as raised:
        await _log_in(accounts, address, password)
    return raised.value


async def test_registration_waits_for_verification_then_approval(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        await register(accounts, email("bo.reg"))
        assert (await _login_error(accounts, email("bo.reg"))).code is ErrorCode.ACCOUNT_PENDING

        mail = await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION)
        assert mail.to == "bo.reg@example.org"
        assert mail.link.startswith("https://dmw.example.invalid/verify?token=dmwv_")
        verified = await accounts.registration.confirm_verification(token_in(mail))
        assert verified.state is AccountState.PENDING_APPROVAL
        await last_email(accounts, EmailTemplate.AWAITING_APPROVAL)
        pending = await accounts.users.list_pending(principal_of(administrator))
        assert [user.email for user in pending] == [email("bo.reg")]

        approved = await accounts.users.approve(principal_of(administrator), verified.id)
        assert approved.state is AccountState.ACTIVE
        assert (await last_email(accounts, EmailTemplate.ACCOUNT_APPROVED)).link.endswith("/login")
        await _log_in(accounts, email("bo.reg"), PASSWORD)
        assert await accounts.users.list_pending(principal_of(administrator)) == []


async def test_open_registration_is_active_once_verified(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock, self_registration="open") as accounts:
        await register(accounts, email("cy.open"))
        mail = await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION)
        user = await accounts.registration.confirm_verification(token_in(mail))
        assert user.state is AccountState.ACTIVE
        await _log_in(accounts, email("cy.open"), PASSWORD)


async def test_closed_registration_refuses(tmp_path: Path, clock: ControlledClock) -> None:
    async with signup_accounts(tmp_path, clock, self_registration="off") as accounts:
        with pytest.raises(DmwError) as raised:
            await register(accounts, email("di.closed"))
        assert raised.value.code is ErrorCode.SELF_REGISTRATION_CLOSED


async def test_a_link_works_once_and_only_until_it_expires(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        await register(accounts, email("ed.once"))
        first = token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        await accounts.registration.request_verification(email("ed.once"), CLIENT_ADDRESS)
        second = token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))

        # Asking again leaves the earlier link working (Johannes, 4 Nov 13:17: a reset mail's
        # link "was not valid" after the person had asked more than once); using one link
        # voids the others, and a used link never works again.
        await accounts.registration.confirm_verification(first)
        with pytest.raises(DmwError) as voided:
            await accounts.registration.confirm_verification(second)
        assert voided.value.code is ErrorCode.EMAIL_LINK_INVALID
        with pytest.raises(DmwError) as used:
            await accounts.registration.confirm_verification(first)
        assert used.value.code is ErrorCode.EMAIL_LINK_INVALID

        await register(accounts, email("fa.late"))
        late = token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        clock.advance(timedelta(minutes=accounts.settings.email_token_lifetime_minutes))
        with pytest.raises(DmwError) as expired:
            await accounts.registration.confirm_verification(late)
        assert expired.value.code is ErrorCode.EMAIL_LINK_INVALID


async def test_an_earlier_reset_link_still_works_after_asking_again(
    tmp_path: Path, clock: ControlledClock
) -> None:
    # Johannes, 4 Nov 13:17: three requests within a minute, then "the reset said the link
    # was not valid". Each mailed link works until it expires or another one is used.
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        await accounts.password_resets.request(administrator.email, CLIENT_ADDRESS)
        first = token_in(await last_email(accounts, EmailTemplate.PASSWORD_RESET))
        await accounts.password_resets.request(administrator.email, CLIENT_ADDRESS)
        second = token_in(await last_email(accounts, EmailTemplate.PASSWORD_RESET))
        assert first != second

        await accounts.password_resets.confirm(first, NEW_PASSWORD)
        await _log_in(accounts, administrator.email, NEW_PASSWORD)
        with pytest.raises(DmwError) as voided:
            await accounts.password_resets.confirm(second, NEW_PASSWORD)
        assert voided.value.code is ErrorCode.EMAIL_LINK_INVALID


async def test_requests_never_reveal_whether_an_email_has_an_account(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        before = len(await sent_emails(accounts))

        # A taken email answers like a new one; only its owner hears of it.
        await register(accounts, administrator.email, name="Someone Else")
        mail = await last_email(accounts, EmailTemplate.ACCOUNT_EXISTS)
        assert mail.to == administrator.email.normalised
        await _log_in(accounts, administrator.email, PASSWORD)

        # Unknown emails: no error, no mail.
        await accounts.password_resets.request(email("nobody.here"), CLIENT_ADDRESS)
        await accounts.registration.request_verification(email("nobody.here"), CLIENT_ADDRESS)
        assert len(await sent_emails(accounts)) == before + 1


async def test_password_reset_ends_every_session_and_connector_and_verifies_the_email(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        session_token = await log_in(accounts, administrator)
        _, connector_id = await _paired(accounts, administrator, Ed25519PrivateKey.generate())
        await accounts.password_resets.request(administrator.email, CLIENT_ADDRESS)
        reset = token_in(await last_email(accounts, EmailTemplate.PASSWORD_RESET))

        # A password the policy refuses does not use up the link.
        with pytest.raises(DmwError) as weak:
            await accounts.password_resets.confirm(reset, Password("short"))
        assert weak.value.code is ErrorCode.INVALID_VALUE
        await accounts.password_resets.confirm(reset, NEW_PASSWORD)

        with pytest.raises(DmwError) as ended:
            await accounts.sessions.authenticate(session_token, SessionTransport.BEARER)
        assert ended.value.code is ErrorCode.AUTHENTICATION_REQUIRED
        # Security review L-2: a connector paired by whoever held the account is revoked.
        (connector,) = await accounts.connector_pairing.list_connectors(principal_of(administrator))
        assert connector.id == connector_id
        assert connector.state is ConnectorDeviceState.REVOKED
        assert (await _login_error(accounts, administrator.email)).code is (
            ErrorCode.INVALID_CREDENTIALS
        )
        await _log_in(accounts, administrator.email, NEW_PASSWORD)
        with pytest.raises(DmwError) as reused:
            await accounts.password_resets.confirm(reset, NEW_PASSWORD)
        assert reused.value.code is ErrorCode.EMAIL_LINK_INVALID

        # A reset link proves the email of an unverified account too.
        await register(accounts, email("fay.forgot"))
        await accounts.password_resets.request(email("fay.forgot"), CLIENT_ADDRESS)
        await accounts.password_resets.confirm(
            token_in(await last_email(accounts, EmailTemplate.PASSWORD_RESET)), NEW_PASSWORD
        )
        error = await _login_error(accounts, email("fay.forgot"), NEW_PASSWORD)
        assert error.details["state"] == AccountState.PENDING_APPROVAL.value


async def test_a_verification_link_is_no_reset_link(tmp_path: Path, clock: ControlledClock) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        await register(accounts, email("gus.mixup"))
        verification = token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        with pytest.raises(DmwError) as raised:
            await accounts.password_resets.confirm(verification, NEW_PASSWORD)
        assert raised.value.code is ErrorCode.EMAIL_LINK_INVALID


async def test_rejected_and_unverified_accounts_are_decided_by_an_administrator(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        await register(accounts, email("hal.reject"))
        await register(accounts, email("ivy.vouched"))
        pending = {
            user.email: user
            for user in await accounts.users.list_pending(principal_of(administrator))
        }

        rejected = await accounts.users.reject(
            principal_of(administrator), pending[email("hal.reject")].id
        )
        assert rejected.state is AccountState.REJECTED
        assert (
            await _login_error(accounts, email("hal.reject"))
        ).code is ErrorCode.ACCOUNT_DISABLED

        # The server sends no mail, so nobody can verify: the administrator vouches.
        approved = await accounts.users.approve(
            principal_of(administrator), pending[email("ivy.vouched")].id
        )
        assert approved.state is AccountState.ACTIVE
        await _log_in(accounts, email("ivy.vouched"), PASSWORD)


async def test_requests_that_send_mail_are_throttled_per_email(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        limit = accounts.settings.request_throttling.requests_per_email
        for _ in range(limit):
            await accounts.password_resets.request(email("jo.often"), CLIENT_ADDRESS)
        with pytest.raises(DmwError) as raised:
            await accounts.password_resets.request(email("jo.often"), CLIENT_ADDRESS)
        assert raised.value.code is ErrorCode.RATE_LIMITED

        clock.advance(timedelta(minutes=accounts.settings.request_throttling.window_minutes))
        await accounts.password_resets.request(email("jo.often"), CLIENT_ADDRESS)
