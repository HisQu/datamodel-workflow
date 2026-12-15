"""Login, sessions, expiry, logout, disabling, rehash on login and a reset during login."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    EmailTemplate,
    Password,
    PasswordCredentials,
    SecretToken,
    SessionState,
    SessionTransport,
    build_accounts_module,
)
from dmw.accounts.adapters.argon2_password_hasher import Argon2PasswordHasher
from dmw.accounts.persistence.sessions import SessionRepository
from dmw.accounts.persistence.users import USERS_COLLECTION_NAME, UserRepository
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.state_machine import IllegalStateTransitionError
from tests.accounts.signup_support import last_email, signup_accounts, token_in
from tests.accounts.support import (
    CLIENT_ADDRESS,
    PASSWORD,
    TEST_CURATABLE_ITEM_KINDS,
    email,
    invite_and_accept,
    log_in,
    principal_of,
    set_up_administrator,
)
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import AccountsModule, Session
    from dmw.kernel.config import DmwSettings
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _assert_rejected(accounts: AccountsModule, token_value: str) -> None:
    with pytest.raises(DmwError) as raised:
        await accounts.sessions.authenticate(SecretToken(token_value), SessionTransport.BEARER)
    assert raised.value.code is ErrorCode.AUTHENTICATION_REQUIRED


async def test_session_authenticates_until_it_expires(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    administrator = await set_up_administrator(accounts)
    token = await log_in(accounts, administrator)

    authenticated = await accounts.sessions.authenticate(token, SessionTransport.BEARER)
    assert authenticated.principal == principal_of(administrator)

    clock.advance(
        timedelta(minutes=accounts.settings.session_lifetime_minutes) - timedelta(seconds=1)
    )
    await accounts.sessions.authenticate(token, SessionTransport.BEARER)
    clock.advance(timedelta(seconds=1))
    await _assert_rejected(accounts, token.value)


async def test_logout_ends_the_session_once(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    token = await log_in(accounts, administrator)
    authenticated = await accounts.sessions.authenticate(token, SessionTransport.BEARER)

    ended = await accounts.sessions.log_out(authenticated.session.id)

    assert ended.stored_state is SessionState.ENDED
    await _assert_rejected(accounts, token.value)
    with pytest.raises(IllegalStateTransitionError) as raised:
        await accounts.sessions.log_out(authenticated.session.id)
    assert raised.value.details["state"] == SessionState.ENDED.value


async def test_a_session_works_only_on_its_own_transport(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    cookie_token = await log_in(accounts, administrator, SessionTransport.COOKIE)

    await accounts.sessions.authenticate(cookie_token, SessionTransport.COOKIE)
    await _assert_rejected(accounts, cookie_token.value)


async def test_wrong_password_and_unknown_email_fail_alike(accounts: AccountsModule) -> None:
    await set_up_administrator(accounts)
    attempts = [
        PasswordCredentials(email=email("ada.admin"), password=Password("wrong fictional pass")),
        PasswordCredentials(email=email("nobody.here"), password=PASSWORD),
    ]

    messages = set()
    for credentials in attempts:
        with pytest.raises(DmwError) as raised:
            await accounts.sessions.log_in_with_password(
                credentials, SessionTransport.BEARER, client_address=CLIENT_ADDRESS
            )
        assert raised.value.code is ErrorCode.INVALID_CREDENTIALS
        messages.add(raised.value.message)
    assert len(messages) == 1


async def test_failed_logins_back_off_before_any_password_is_checked(
    accounts: AccountsModule, clock: ControlledClock
) -> None:
    """Security review M-2: after the free failures (5 per email by default), even the
    right password is refused until the lock passes; then it logs in and clears the count."""
    administrator = await set_up_administrator(accounts)
    wrong = PasswordCredentials(email=administrator.email, password=Password("wrong guess 123"))
    right = PasswordCredentials(email=administrator.email, password=PASSWORD)
    for _ in range(6):
        with pytest.raises(DmwError) as raised:
            await accounts.sessions.log_in_with_password(
                wrong, SessionTransport.BEARER, client_address=CLIENT_ADDRESS
            )
        assert raised.value.code is ErrorCode.INVALID_CREDENTIALS

    with pytest.raises(DmwError) as raised:
        await accounts.sessions.log_in_with_password(
            right, SessionTransport.BEARER, client_address=CLIENT_ADDRESS
        )
    assert raised.value.code is ErrorCode.RATE_LIMITED
    assert raised.value.details["retry_after_seconds"] == 15

    clock.advance(timedelta(seconds=15))
    await accounts.sessions.log_in_with_password(
        right, SessionTransport.BEARER, client_address=CLIENT_ADDRESS
    )


async def test_disabling_ends_sessions_and_blocks_login_until_enabled(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    member = await invite_and_accept(accounts, administrator, "kim.member")
    token = await log_in(accounts, member)

    await accounts.users.disable(principal_of(administrator), member.id)

    await _assert_rejected(accounts, token.value)
    with pytest.raises(DmwError) as raised:
        await log_in(accounts, member)
    assert raised.value.code is ErrorCode.ACCOUNT_DISABLED
    with pytest.raises(IllegalStateTransitionError):
        await accounts.users.disable(principal_of(administrator), member.id)

    await accounts.users.enable(principal_of(administrator), member.id)
    await log_in(accounts, member)


async def test_login_rehashes_a_password_after_the_parameters_change(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> None:
    administrator = await set_up_administrator(accounts)
    stronger_hashing = mongo_accounts_settings.accounts.password_hashing.model_copy(
        update={"time_cost": 2}
    )
    stronger_settings = mongo_accounts_settings.accounts.model_copy(
        update={"password_hashing": stronger_hashing}
    )

    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        users = UserRepository(connection.document_collection(USERS_COLLECTION_NAME))
        before = await users.find_credentials_by_email(administrator.email)
        await log_in(
            build_accounts_module(
                connection,
                stronger_settings,
                connector_hub=mongo_accounts_settings.threads.connector_hub,
                clock=clock,
                events=EventBus(),
                curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
                data_volume=ROOMY_DATA_VOLUME,
            ),
            administrator,
        )
        after = await users.find_credentials_by_email(administrator.email)

    assert before is not None
    assert after is not None
    assert Argon2PasswordHasher(stronger_hashing).needs_rehash(before.password_hash)
    assert not Argon2PasswordHasher(stronger_hashing).needs_rehash(after.password_hash)
    await log_in(accounts, administrator)


@pytest.mark.parametrize("reset_during", ["rehash", "session_insert"])
async def test_a_login_that_checked_the_old_password_starts_no_session_after_a_reset(
    tmp_path: Path, clock: ControlledClock, monkeypatch: pytest.MonkeyPatch, *, reset_during: str
) -> None:
    """Spec: final review of the seed format (P1): a login checks the old password; before it
    writes its session, the owner resets the password, which ends every session. The login is
    refused like a wrong password, and no session of it stays active."""
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        await accounts.password_resets.request(administrator.email, CLIENT_ADDRESS)
        reset = token_in(await last_email(accounts, EmailTemplate.PASSWORD_RESET))
        new_password = Password("the owner's new fictional passphrase")
        started: list[tuple[SessionRepository, Session]] = []
        resets: list[None] = []
        original_rehash = UserRepository.replace_password_hash
        original_insert = SessionRepository.insert

        async def reset_meanwhile() -> None:
            if not resets:
                resets.append(None)
                await accounts.password_resets.confirm(reset, new_password)

        async def rehash(self: UserRepository, *args: object, **kwargs: object) -> bool:
            if reset_during == "rehash":
                await reset_meanwhile()
            return await original_rehash(self, *args, **kwargs)  # type: ignore[arg-type]

        async def insert(self: SessionRepository, session: Session, *args: object) -> None:
            if reset_during == "session_insert":
                await reset_meanwhile()
            started.append((self, session))
            await original_insert(self, session, *args)  # type: ignore[arg-type]

        with monkeypatch.context() as interleaved:
            interleaved.setattr(Argon2PasswordHasher, "needs_rehash", lambda _self, _hash: True)
            interleaved.setattr(UserRepository, "replace_password_hash", rehash)
            interleaved.setattr(SessionRepository, "insert", insert)
            with pytest.raises(DmwError) as refused:
                await log_in(accounts, administrator)

        assert resets
        assert refused.value.code is ErrorCode.INVALID_CREDENTIALS
        for repository, session in started:
            stored = await repository.find_by_id(session.id)
            assert stored is not None
            assert stored.stored_state is not SessionState.ACTIVE
        await accounts.sessions.log_in_with_password(
            PasswordCredentials(email=administrator.email, password=new_password),
            SessionTransport.BEARER,
            client_address=CLIENT_ADDRESS,
        )
