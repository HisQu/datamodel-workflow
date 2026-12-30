"""The installation's own account takes no credential and acts by none (ADR-0037 D1, accounts.md
"As built: the installation's account and its project"): its one session is opened in process.
Against MongoDB; a credential that must not count is stored on it first. Fictional people only."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from dmw.accounts import (
    AccountState,
    Action,
    EmailTemplate,
    Password,
    PasswordCredentials,
    ProjectResource,
    SecretToken,
    SessionTransport,
    TokenScope,
)
from dmw.accounts.domain.email_tokens import EmailTokenPurpose
from dmw.accounts.domain.identifiers import SessionId
from dmw.accounts.domain.sessions import Authentication, AuthenticationMethod
from dmw.accounts.persistence.storage import MongoAccountRecords
from dmw.accounts.services.email_links import EmailTokenIssuer, WebAppLinks
from dmw.kernel.config import load_settings
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.signup_support import last_email, register, sent_emails, token_in
from tests.accounts.support import (
    CLIENT_ADDRESS,
    PASSWORD,
    email,
    open_test_accounts,
    principal_of,
    set_up_administrator,
)
from tests.accounts.test_companion_identity import _CONFIGURATION, ISSUER, RESEARCHSPACE
from tests.accounts.test_connectors import _paired, _signature

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable
    from pathlib import Path

    from dmw.accounts import AccountsModule, EmailAddress, User
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

NEW_PASSWORD: Final = Password("a different fictional passphrase")
HOUR: Final = timedelta(hours=1)


@dataclass(frozen=True, slots=True)
class _World:
    accounts: AccountsModule
    records: MongoAccountRecords
    installation: User
    person: User

    async def log_in(self, address: EmailAddress, password: Password) -> None:
        await self.accounts.sessions.log_in_with_password(
            PasswordCredentials(email=address, password=password),
            SessionTransport.BEARER,
            client_address=CLIENT_ADDRESS,
        )


@pytest_asyncio.fixture
async def world(tmp_path: Path, clock: ControlledClock) -> AsyncIterator[_World]:
    configuration = f'self_registration = "open"\n{_CONFIGURATION}'
    async with open_test_accounts(tmp_path, clock, extra_configuration=configuration) as accounts:
        settings = load_settings(local_configuration_file=tmp_path / "local.toml")
        async with open_mongo_database_connection(settings.mongo) as connection:
            yield _World(
                accounts=accounts,
                records=MongoAccountRecords(connection),
                installation=await accounts.installation.account(),
                person=await set_up_administrator(accounts),
            )


async def _refusal(request: Awaitable[object]) -> tuple[ErrorCode, str] | None:
    """What a refused request says, its code and its words; None if it was granted."""
    try:
        await request
    except DmwError as refused:
        return refused.code, refused.message
    return None


async def test_a_reset_and_a_sign_up_mail_a_person_and_never_the_installation(
    world: _World,
) -> None:
    for address in (world.installation.email, world.person.email):
        await world.accounts.password_resets.request(address, CLIENT_ADDRESS)
        await register(world.accounts, address)

    mails = await sent_emails(world.accounts)
    person = world.person.email.normalised
    assert {(mail.to, mail.template) for mail in mails} == {
        (person, EmailTemplate.PASSWORD_RESET),
        (person, EmailTemplate.ACCOUNT_EXISTS),
    }
    assert await world.records.users.find_installation() == world.installation
    link = token_in(await last_email(world.accounts, EmailTemplate.PASSWORD_RESET))
    await world.accounts.password_resets.confirm(link, NEW_PASSWORD)
    await world.log_in(world.person.email, NEW_PASSWORD)


@pytest.mark.parametrize("purpose", list(EmailTokenPurpose))
async def test_a_link_for_the_installations_account_works_as_little_as_an_unknown_one(
    world: _World, clock: ControlledClock, purpose: EmailTokenPurpose
) -> None:
    issuer = EmailTokenIssuer(
        tokens=world.records.email_tokens, clock=clock, lifetime=HOUR, links=WebAppLinks("")
    )
    page = await issuer.issue_link(world.installation, purpose)

    async def use(token: str) -> None:
        if purpose is EmailTokenPurpose.RESET_PASSWORD:
            await world.accounts.password_resets.confirm(SecretToken(token), NEW_PASSWORD)
        else:
            await world.accounts.registration.confirm_verification(SecretToken(token))

    refused = await _refusal(use(page.partition("token=")[2]))
    assert refused is not None
    assert refused == await _refusal(use(f"{purpose.token_purpose}fictional-unknown"))
    assert await world.records.users.find_installation() == world.installation
    assert await world.records.users.find_credentials_by_id(world.installation.id) is None


async def test_a_password_stored_on_the_installations_account_proves_and_opens_nothing(
    world: _World,
) -> None:
    persons = await world.records.users.find_credentials_by_id(world.person.id)
    assert persons is not None
    account = await world.records.users.mark_email_verified(
        world.installation,
        target=AccountState.ACTIVE,
        generation=world.installation.credential_generation,
        password_hash=persons.password_hash,
    )
    assert account is not None

    stored = PasswordCredentials(email=account.email, password=PASSWORD)
    proven = Authentication(
        account.id, AuthenticationMethod.PASSWORD, account.credential_generation
    )
    unknown = await _refusal(world.log_in(email("nobody.here"), PASSWORD))
    assert unknown is not None
    assert [
        await _refusal(
            world.accounts.sessions.confirm_password(stored, client_address=CLIENT_ADDRESS)
        ),
        await _refusal(world.accounts.sessions.start(proven, SessionTransport.BEARER)),
    ] == [unknown, unknown]
    await world.log_in(world.person.email, PASSWORD)


async def test_only_the_session_opened_in_process_counts_and_it_may_write_dmw(
    world: _World,
) -> None:
    sessions, installation = world.accounts.sessions, world.accounts.installation
    opened = await installation.open_session()
    other = SecretToken("dmws_fictional-session-a-password-opened")
    by_password = replace(
        opened.session,
        id=SessionId.generate(),
        authentication_method=AuthenticationMethod.PASSWORD,
    )
    await world.records.sessions.insert(by_password, other.digest())

    signed_in = await sessions.authenticate(opened.token, SessionTransport.BEARER)
    refused = await _refusal(sessions.authenticate(other, SessionTransport.BEARER))

    assert refused is not None
    assert refused[0] is ErrorCode.AUTHENTICATION_REQUIRED
    dmw = await installation.own_dmw_project(None)
    may_write = [
        await world.accounts.access.can(who, Action.PROPOSE_CHANGE, ProjectResource(dmw))
        for who in (signed_in.principal, principal_of(world.person))
    ]
    assert may_write == [True, False]


async def test_no_token_pc_or_app_sign_in_acts_as_the_installation(
    world: _World, monkeypatch: pytest.MonkeyPatch
) -> None:
    accounts, account = world.accounts, world.installation
    tokens, identity = accounts.scoped_tokens, accounts.companion_identity
    connectors, key = accounts.connector_authentication, Ed25519PrivateKey.generate()
    scope, project = TokenScope(kind="git_access", attributes={}), ProjectId.generate()
    _, pc = await _paired(accounts, account, key)
    with monkeypatch.context() as as_a_person:
        as_a_person.setattr(type(account), "may_hold_credential", True, raising=False)
        issued = await tokens.issue(
            user_id=account.id, project_id=project, scope=scope, lifetime=HOUR
        )
        subject = (await identity.link_for_login(RESEARCHSPACE, account)).app_subject
    nonce = connectors.issue_challenge().nonce
    signature = _signature(key, pc, nonce)

    refusals = [
        await _refusal(request)
        for request in (
            connectors.authenticate(nonce=nonce, connector_id=pc, signature=signature),
            tokens.authenticate(issued.token),
            tokens.issue(user_id=account.id, project_id=project, scope=scope, lifetime=HOUR),
            identity.resolve_actor(RESEARCHSPACE, issuer=ISSUER, subject=subject),
            identity.link_for_login(RESEARCHSPACE, account),
        )
    ]

    assert [refusal and refusal[0] for refusal in refusals] == [
        ErrorCode.AUTHENTICATION_REQUIRED,
        ErrorCode.AUTHENTICATION_REQUIRED,
        ErrorCode.ACCOUNT_DISABLED,
        ErrorCode.PERMISSION_DENIED,
        ErrorCode.PERMISSION_DENIED,
    ]
    assert await connectors.active_connector(pc) is None
