"""Changing one's own password sets a new credential (#338, S2, PRV-174): one write at the
credential generation the current password was checked at, which starts the next one. So an
email link issued before the change proves nothing after it, and a reset between the check and
the write wins. Each test defends one of the two conditions. Fictional people and passwords."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import EmailTemplate, Password, SessionTransport
from dmw.accounts.services.sessions import PasswordCredentials, SessionService
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.signup_support import last_email, signup_accounts, token_in
from tests.accounts.support import CLIENT_ADDRESS, PASSWORD, log_in, set_up_administrator
from tests.accounts.test_registration import NEW_PASSWORD, _log_in, _login_error

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import AccountsModule, SecretToken, User
    from dmw.accounts.domain.sessions import Authentication
    from dmw.accounts.services.request_throttle import ClientAddress
    from dmw.accounts.services.sessions import AuthenticatedSession
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

RESET_PASSWORD = Password("a fictional passphrase from the reset")


async def _signed_in(accounts: AccountsModule, user: User) -> AuthenticatedSession:
    return await accounts.sessions.authenticate(
        await log_in(accounts, user), SessionTransport.BEARER
    )


async def _reset_link(accounts: AccountsModule, user: User) -> SecretToken:
    await accounts.password_resets.request(user.email, CLIENT_ADDRESS)
    return token_in(await last_email(accounts, EmailTemplate.PASSWORD_RESET))


async def test_a_reset_link_asked_for_before_a_change_proves_nothing_after_it(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """Real path. It fails if the write does not start the next generation."""
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        earlier = await _reset_link(accounts, administrator)

        await accounts.own_account.change_password(
            await _signed_in(accounts, administrator),
            PASSWORD,
            NEW_PASSWORD,
            client_address=CLIENT_ADDRESS,
        )

        with pytest.raises(DmwError) as refused:
            await accounts.password_resets.confirm(earlier, RESET_PASSWORD)
        assert refused.value.code is ErrorCode.EMAIL_LINK_INVALID
        await _log_in(accounts, administrator.email, NEW_PASSWORD)


async def test_a_reset_between_the_check_and_the_write_wins(
    tmp_path: Path, clock: ControlledClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Double: the current password's check is wrapped so that a real reset lands right after
    it. It fails if the write does not require the generation the check read."""
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        signed_in = await _signed_in(accounts, administrator)
        link = await _reset_link(accounts, administrator)
        check = SessionService.confirm_password

        async def check_then_reset(
            self: SessionService,
            credentials: PasswordCredentials,
            *,
            client_address: ClientAddress,
        ) -> Authentication:
            checked = await check(self, credentials, client_address=client_address)
            await accounts.password_resets.confirm(link, RESET_PASSWORD)
            return checked

        with monkeypatch.context() as patched:
            patched.setattr(SessionService, "confirm_password", check_then_reset)
            with pytest.raises(DmwError) as refused:
                await accounts.own_account.change_password(
                    signed_in, PASSWORD, NEW_PASSWORD, client_address=CLIENT_ADDRESS
                )

        assert refused.value.code is ErrorCode.INVALID_CREDENTIALS
        await _log_in(accounts, administrator.email, RESET_PASSWORD)
        assert (await _login_error(accounts, administrator.email, NEW_PASSWORD)).code is (
            ErrorCode.INVALID_CREDENTIALS
        )
