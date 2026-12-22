"""A grant made in a session that a reset ends meanwhile is undone (PRV-179, slice 1c): a
person's Git token, a PC approved in the browser and a companion sign-in. Each test runs a real
password reset just before the grant's write, so the reset's ends ran before the grant existed
and could not find it; the grant's own re-check of its session must. Against MongoDB, with
the sign-in engine a fake; fictional people and passwords."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from dmw.accounts import (
    ConnectorDeviceState,
    EmailTemplate,
    ScopedTokenState,
    SessionTransport,
    SystemGroup,
)
from dmw.accounts.persistence.connectors import ConnectorDeviceRepository
from dmw.accounts.persistence.scoped_tokens import ScopedTokenRepository
from dmw.api.git_access import AccountsGitAccess
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.signup_support import last_email, token_in
from tests.accounts.support import (
    CLIENT_ADDRESS,
    create_project,
    invite_and_accept,
    join_project_group,
    log_in,
    principal_of,
    set_up_administrator,
)
from tests.accounts.test_connectors import _device
from tests.accounts.test_credential_ends import (  # noqa: F401 - the fixtures of its world
    NEW_PASSWORD,
    accounts,
    engine,
)

if TYPE_CHECKING:
    from dmw.accounts import (
        AccountsModule,
        AuthenticatedSession,
        ConnectorDevice,
        ScopedToken,
        User,
    )
    from dmw.accounts.domain.credentials import TokenDigest
    from tests.accounts.test_companion_identity import FakeEngine

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _member(accounts: AccountsModule) -> tuple[User, User, AuthenticatedSession]:  # noqa: F811
    administrator = await set_up_administrator(accounts)
    mira = await invite_and_accept(accounts, administrator, "mira.member")
    signed_in = await accounts.sessions.authenticate(
        await log_in(accounts, mira), SessionTransport.BEARER
    )
    return administrator, mira, signed_in


async def _reset(accounts: AccountsModule, person: User) -> None:  # noqa: F811
    """A real password reset of `person`, with all its ends: each test runs it inside the
    grant's write, just before it, as a reset that finishes just before the write would."""
    await accounts.password_resets.request(person.email, CLIENT_ADDRESS)
    link = token_in(await last_email(accounts, EmailTemplate.PASSWORD_RESET))
    await accounts.password_resets.confirm(link, NEW_PASSWORD)


async def test_a_git_token_asked_for_in_a_session_a_reset_ends_meanwhile_is_revoked(
    accounts: AccountsModule,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    administrator, mira, signed_in = await _member(accounts)
    project = await create_project(accounts, administrator, "Fictional letters")
    await join_project_group(accounts, administrator, project.id, SystemGroup.READERS, mira)
    written: list[tuple[ScopedTokenRepository, TokenDigest]] = []
    inserting = ScopedTokenRepository.insert

    async def after_a_reset(
        repository: ScopedTokenRepository, token: ScopedToken, digest: TokenDigest
    ) -> None:
        await _reset(accounts, mira)
        written.append((repository, digest))
        await inserting(repository, token, digest)

    monkeypatch.setattr(ScopedTokenRepository, "insert", after_a_reset)
    git_access = AccountsGitAccess(accounts, lifetime=timedelta(hours=1))

    with pytest.raises(DmwError) as refused:
        await git_access.issue(
            principal_of(mira),
            project.id,
            label="fictional",
            connector_id=None,
            session=signed_in.session.id,
        )

    assert refused.value.code is ErrorCode.AUTHENTICATION_REQUIRED
    ((repository, digest),) = written
    token = await repository.find_by_digest(digest)
    assert token is not None
    assert token.stored_state is ScopedTokenState.REVOKED


async def test_a_pc_approved_in_a_session_a_reset_ends_meanwhile_is_revoked(
    accounts: AccountsModule,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, mira, signed_in = await _member(accounts)
    pairing = accounts.connector_pairing
    started = await pairing.start(_device(Ed25519PrivateKey.generate()))
    inserting = ConnectorDeviceRepository.insert

    async def after_a_reset(repository: ConnectorDeviceRepository, device: ConnectorDevice) -> bool:
        await _reset(accounts, mira)
        return await inserting(repository, device)

    monkeypatch.setattr(ConnectorDeviceRepository, "insert", after_a_reset)

    with pytest.raises(DmwError) as refused:
        await pairing.approve(signed_in.principal, started.user_code, session=signed_in.session.id)

    assert refused.value.code is ErrorCode.AUTHENTICATION_REQUIRED
    devices = await pairing.list_connectors(principal_of(mira))
    assert [device.state for device in devices] == [ConnectorDeviceState.REVOKED]


async def test_a_companion_sign_in_in_a_session_a_reset_ends_meanwhile_is_ended(
    accounts: AccountsModule,  # noqa: F811
    engine: FakeEngine,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, mira, signed_in = await _member(accounts)
    login = accounts.companion_login
    assert login is not None
    accepting = engine.accept_login

    async def after_a_reset(challenge: str, *, subject: str) -> str:
        await _reset(accounts, mira)
        return await accepting(challenge, subject=subject)

    monkeypatch.setattr(engine, "accept_login", after_a_reset)

    with pytest.raises(DmwError) as refused:
        await login.complete_login("login-1", signed_in)

    assert refused.value.code is ErrorCode.AUTHENTICATION_REQUIRED
    (subject,) = engine.accepted_logins
    # The reset's ends revoked the subject before the engine accepted it; the re-check after.
    assert engine.revoked == [subject, subject]
