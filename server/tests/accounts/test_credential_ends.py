"""What ends when an account's credentials end (PRV-179; L-2, ADR-0024, accounts.md
invariant 8), against MongoDB: a password change, a reset and a disable each end what
`CredentialEnds` says, an enable revives nothing, and a step that fails holds up none after
it. Fictional people, passwords and devices."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from dmw.accounts import (
    ConnectorDeviceState,
    EmailTemplate,
    Password,
    SessionTransport,
    TokenScope,
    build_accounts_module,
)
from dmw.accounts.services.credential_ends import CredentialEnds
from dmw.accounts.services.scoped_tokens import ScopedTokenService
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.ids import ProjectId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.signup_support import last_email, token_in
from tests.accounts.support import (
    CLIENT_ADDRESS,
    PASSWORD,
    TEST_CURATABLE_ITEM_KINDS,
    accounts_test_settings,
    invite_and_accept,
    log_in,
    principal_of,
    set_up_administrator,
)
from tests.accounts.test_companion_identity import _CONFIGURATION, RESEARCHSPACE, FakeEngine
from tests.accounts.test_connectors import _paired
from tests.mongo_databases import leased_database
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.accounts import AccountsModule, SecretToken, User
    from dmw.kernel.ids import ConnectorId, UserId
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

NEW_PASSWORD: Final = Password("a different fictional passphrase")
THIRD_PASSWORD: Final = Password("yet another fictional passphrase")


@pytest.fixture
def engine() -> FakeEngine:
    return FakeEngine()


@pytest_asyncio.fixture
async def accounts(
    tmp_path: Path, clock: ControlledClock, engine: FakeEngine
) -> AsyncIterator[AccountsModule]:
    with leased_database() as database_name:
        settings = accounts_test_settings(
            tmp_path, database_name=database_name, extra_configuration=_CONFIGURATION
        )
        async with open_mongo_database_connection(settings.mongo) as connection:
            module = build_accounts_module(
                connection,
                settings.accounts,
                connector_hub=settings.threads.connector_hub,
                clock=clock,
                events=EventBus(),
                oidc_engine=engine,
                curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
                data_volume=ROOMY_DATA_VOLUME,
            )
            await module.ensure_storage_ready()
            yield module


@dataclass(frozen=True, slots=True)
class _Grants:
    """Everything that lets a client act as Mira: what the table's columns name."""

    administrator: User
    mira: User
    this_session: SecretToken
    other_session: SecretToken
    tokens: tuple[SecretToken, ...]
    """One of each kind: a person's Git token, an agent session's, a tool upload's."""
    pc: ConnectorId
    companion_subject: str


async def _grants(accounts: AccountsModule) -> _Grants:
    administrator = await set_up_administrator(accounts)
    mira = await invite_and_accept(accounts, administrator, "mira.member")
    project = ProjectId.generate()
    tokens = []
    for kind in ("git_access", "thread_agent_session", "tool_output_upload"):
        issued = await accounts.scoped_tokens.issue(
            user_id=mira.id,
            project_id=project,
            scope=TokenScope(kind=kind, attributes={"label": "fictional"}),
            lifetime=timedelta(hours=168),
        )
        tokens.append(issued.token)
    _, pc = await _paired(accounts, mira, Ed25519PrivateKey.generate())
    link = await accounts.companion_identity.link_for_login(RESEARCHSPACE, mira)
    return _Grants(
        administrator=administrator,
        mira=mira,
        this_session=await log_in(accounts, mira),
        other_session=await log_in(accounts, mira),
        tokens=tuple(tokens),
        pc=pc,
        companion_subject=link.app_subject,
    )


async def _change(
    accounts: AccountsModule,
    grants: _Grants,
    current: Password = PASSWORD,
    new: Password = NEW_PASSWORD,
) -> None:
    signed_in = await accounts.sessions.authenticate(grants.this_session, SessionTransport.BEARER)
    await accounts.own_account.change_password(
        signed_in, current, new, client_address=CLIENT_ADDRESS
    )


async def _reset(accounts: AccountsModule, grants: _Grants) -> None:
    await accounts.password_resets.request(grants.mira.email, CLIENT_ADDRESS)
    link = token_in(await last_email(accounts, EmailTemplate.PASSWORD_RESET))
    await accounts.password_resets.confirm(link, NEW_PASSWORD)


async def _disable(accounts: AccountsModule, grants: _Grants) -> None:
    await accounts.users.disable(principal_of(grants.administrator), grants.mira.id)


def _token_step_fails_once(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The step that ends the scoped tokens fails at its first call (a double); the calls."""
    original = ScopedTokenService.revoke_all_of
    calls: list[str] = []

    async def failing_once(tokens: ScopedTokenService, user_id: UserId) -> int:
        calls.append("tokens")
        if calls == ["tokens"]:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Fictional: the database went away.")
        return await original(tokens, user_id)

    monkeypatch.setattr(ScopedTokenService, "revoke_all_of", failing_once)
    return calls


async def _session_works(accounts: AccountsModule, token: SecretToken) -> bool:
    """Whether the session acts; refused only as a client is, any other error raises."""
    try:
        await accounts.sessions.authenticate(token, SessionTransport.BEARER)
    except DmwError as error:
        if error.code is not ErrorCode.AUTHENTICATION_REQUIRED:
            raise
        return False
    return True


async def _tokens_work(accounts: AccountsModule, grants: _Grants) -> list[bool]:
    """For each scoped token, whether it acts; refused only as a client is."""
    working = []
    for token in grants.tokens:
        try:
            await accounts.scoped_tokens.authenticate(token)
        except DmwError as error:
            if error.code is not ErrorCode.AUTHENTICATION_REQUIRED:
                raise
            working.append(False)
        else:
            working.append(True)
    return working


async def _ends_nothing(ends: CredentialEnds, user_id: UserId) -> None:
    del ends, user_id


async def _pc_state(accounts: AccountsModule, grants: _Grants) -> ConnectorDeviceState:
    devices = await accounts.connector_pairing.list_connectors(principal_of(grants.mira))
    (pc,) = [device for device in devices if device.id == grants.pc]
    return pc.state


@pytest.mark.parametrize(
    ("event", "this_session_stays", "pc_after"),
    [
        ("change", True, ConnectorDeviceState.REVOKED),
        ("reset", False, ConnectorDeviceState.REVOKED),
        ("disable", False, ConnectorDeviceState.ACTIVE),
    ],
)
async def test_each_event_ends_what_the_table_says_and_an_enable_revives_nothing(
    accounts: AccountsModule,
    engine: FakeEngine,
    monkeypatch: pytest.MonkeyPatch,
    event: str,
    *,
    this_session_stays: bool,
    pc_after: ConnectorDeviceState,
) -> None:
    grants = await _grants(accounts)
    assert await _tokens_work(accounts, grants) == [True, True, True]
    assert await _session_works(accounts, grants.other_session)

    match event:
        case "change":
            await _change(accounts, grants)
        case "reset":
            await _reset(accounts, grants)
        case _:
            await _disable(accounts, grants)

    assert await _session_works(accounts, grants.this_session) is this_session_stays
    assert not await _session_works(accounts, grants.other_session)
    assert await _tokens_work(accounts, grants) == [False, False, False]
    assert await _pc_state(accounts, grants) is pc_after
    assert engine.revoked == [grants.companion_subject]
    if event == "disable":
        # The enable's own ends do nothing here (a double): what the disable ended stays ended.
        monkeypatch.setattr(CredentialEnds, "account_closed", _ends_nothing)
        await accounts.users.enable(principal_of(grants.administrator), grants.mira.id)
        assert not await _session_works(accounts, grants.other_session)
        assert await _tokens_work(accounts, grants) == [False, False, False]


async def test_a_change_whose_token_step_fails_ends_the_rest_and_a_second_change_ends_all(
    accounts: AccountsModule, engine: FakeEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The token step fails once (a double): the change answers with its error, the new
    password stands, and the companion step after it has run. Changing it again, with the new
    password as the current one, ends the tokens too."""
    grants = await _grants(accounts)
    _token_step_fails_once(monkeypatch)

    with pytest.raises(DmwError) as failed:
        await _change(accounts, grants)
    assert failed.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert not await _session_works(accounts, grants.other_session)
    assert await _pc_state(accounts, grants) is ConnectorDeviceState.REVOKED
    assert await _tokens_work(accounts, grants) == [True, True, True]
    assert engine.revoked == [grants.companion_subject]

    await _change(accounts, grants, current=NEW_PASSWORD, new=THIRD_PASSWORD)
    assert await _tokens_work(accounts, grants) == [False, False, False]


async def test_a_change_ends_the_pcs_before_the_tokens(
    accounts: AccountsModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No token is issued to a PC still connected: when the tokens end, the PC already has."""
    grants = await _grants(accounts)
    original = ScopedTokenService.revoke_all_of
    pc_when_tokens_end: list[ConnectorDeviceState] = []

    async def noting_the_pc(tokens: ScopedTokenService, user_id: UserId) -> int:
        pc_when_tokens_end.append(await _pc_state(accounts, grants))
        return await original(tokens, user_id)

    monkeypatch.setattr(ScopedTokenService, "revoke_all_of", noting_the_pc)
    await _change(accounts, grants)

    assert pc_when_tokens_end == [ConnectorDeviceState.REVOKED]


async def test_a_disable_whose_token_step_fails_ends_the_rest_and_the_enable_ends_the_tokens(
    accounts: AccountsModule, engine: FakeEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A disable whose token step fails once (a double) still ends the companion sign-ins
    after it; the enable then ends the tokens before the account is active again."""
    grants = await _grants(accounts)
    calls = _token_step_fails_once(monkeypatch)

    with pytest.raises(DmwError) as failed:
        await _disable(accounts, grants)
    assert failed.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert engine.revoked == [grants.companion_subject]
    assert not await _session_works(accounts, grants.other_session)

    assert await _tokens_work(accounts, grants) == [False, False, False]  # refused while off

    await accounts.users.enable(principal_of(grants.administrator), grants.mira.id)
    # The disable's token step never ended a token; the enable's did.
    assert calls == ["tokens", "tokens"]
    assert await _tokens_work(accounts, grants) == [False, False, False]
    assert await _session_works(accounts, await log_in(accounts, grants.mira))


async def test_enabling_an_active_account_ends_nothing(
    accounts: AccountsModule, engine: FakeEngine
) -> None:
    grants = await _grants(accounts)

    with pytest.raises(DmwError) as refused:
        await accounts.users.enable(principal_of(grants.administrator), grants.mira.id)

    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert await _session_works(accounts, grants.other_session)
    assert await _tokens_work(accounts, grants) == [True, True, True]
    assert engine.revoked == []


async def test_a_reset_while_the_sign_in_engine_is_down_ends_its_sign_ins_once_it_answers(
    accounts: AccountsModule, engine: FakeEngine
) -> None:
    """The reset succeeds with the engine down; the engine's sign-ins are recorded as owed
    and the retry task ends them once it answers, as after a disable."""
    grants = await _grants(accounts)
    login = accounts.companion_login
    assert login is not None
    engine.revocation_fails = True

    await _reset(accounts, grants)

    assert engine.revoked == []
    assert await _tokens_work(accounts, grants) == [False, False, False]
    engine.revocation_fails = False
    assert await login.retry_due_revocations() == 1
    assert engine.revoked == [grants.companion_subject]
