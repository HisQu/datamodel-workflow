"""Helpers for accounts tests. All people, emails and names are fictional."""

from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final
from urllib.parse import parse_qs, urlsplit

from pymongo import MongoClient

from dmw.accounts import (
    AccountRole,
    ClientAddress,
    DisplayName,
    EmailAddress,
    EmailTemplate,
    InvitationTerms,
    InvitedMembership,
    ItemKindName,
    Password,
    PasswordCredentials,
    Principal,
    ProjectName,
    ProjectRole,
    RecordingEmailSender,
    SecretToken,
    SessionTransport,
    build_accounts_module,
)
from dmw.content.public.project import CURATABLE_ITEM_KINDS
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator
    from pathlib import Path

    from dmw.accounts import AccountsModule, EmailSender, Project, User
    from dmw.kernel.config import DmwSettings

TEST_MONGO_URL: Final = os.environ.get("DMW_TEST_MONGO_URL")
"""Read at import, before the autouse fixture clears every DMW_ variable."""

TEST_DATABASE_PREFIX: Final = "test_accounts_"
CONNECTOR_TEST_DATABASE_PREFIX: Final = "test_m3a_"
SERVER_ORIGIN: Final = "https://dmw.example.invalid"
SETUP_TOKEN: Final = "fictional-setup-token-0123456789abcdef"  # noqa: S105 - fictional
PASSWORD: Final = Password("correct horse battery staple")
CLIENT_ADDRESS: Final = ClientAddress("192.0.2.10")
"""A documentation address (RFC 5737), for logins from tests."""
"""A fictional password that meets the default policy."""

TEST_CURATABLE_ITEM_KINDS: Final = frozenset(ItemKindName(kind) for kind in CURATABLE_ITEM_KINDS)
"""The kinds the server gives module A: a project's creator curates them by default."""

PROJECT_CREATION_OFF: Final = """
[accounts.member_permissions]
create_projects = false
"""
"""Configuration in which only administrators create projects (J-1)."""

CREATOR_CURATES_NOTHING: Final = """
[accounts.member_permissions]
creator_curates = false
"""
"""Configuration in which a project's creator gets no curator assignment: for tests of the
review rules, whose curators are all assigned explicitly."""

FAST_HASHING_CONFIGURATION: Final = """
[accounts.password_hashing]
time_cost = 1
memory_cost_kibibytes = 8192
parallelism = 1
"""


class ControlledClock:
    """A `Clock` that moves only when told to."""

    def __init__(self) -> None:
        self._now = datetime(2026, 10, 19, 9, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self._now

    def advance(self, duration: timedelta) -> None:
        self._now += duration


@contextmanager
def disposable_test_database(prefix: str = TEST_DATABASE_PREFIX) -> Iterator[str]:
    """The name of a fresh test database, dropped afterwards."""
    name = f"{prefix}{uuid.uuid4().hex[:12]}"
    try:
        yield name
    finally:
        if TEST_MONGO_URL is not None:
            client: MongoClient[dict[str, object]]
            with MongoClient(TEST_MONGO_URL) as client:
                client.drop_database(name)


def accounts_test_settings(
    tmp_path: Path,
    *,
    database_name: str,
    extra_configuration: str = "",
) -> DmwSettings:
    """Settings for the test MongoDB, with fast hashing and a setup token."""
    if TEST_MONGO_URL is None:
        message = "This helper needs DMW_TEST_MONGO_URL; mark the test mongo_integration."
        raise RuntimeError(message)
    return settings_with_local_configuration(
        tmp_path,
        f"""
        [mongo]
        connection_url = "{TEST_MONGO_URL}"
        database_name = "{database_name}"

        [accounts]
        first_administrator_setup_token = "{SETUP_TOKEN}"
        {extra_configuration}
        {FAST_HASHING_CONFIGURATION}

        [threads.connector_hub]
        public_origin = "{SERVER_ORIGIN}"
        """,
    )


@asynccontextmanager
async def open_test_accounts(
    tmp_path: Path,
    clock: ControlledClock,
    *,
    database_prefix: str = TEST_DATABASE_PREFIX,
    extra_configuration: str = "",
    email_sender: EmailSender | None = None,
) -> AsyncIterator[AccountsModule]:
    """The accounts module on a fresh test database, its storage ready, dropped afterwards.
    `extra_configuration` is TOML inside `[accounts]` (see `accounts_test_settings`)."""
    with disposable_test_database(database_prefix) as database_name:
        settings = accounts_test_settings(
            tmp_path, database_name=database_name, extra_configuration=extra_configuration
        )
        async with open_mongo_database_connection(settings.mongo) as connection:
            module = build_accounts_module(
                connection,
                settings.accounts,
                connector_hub=settings.threads.connector_hub,
                clock=clock,
                events=EventBus(),
                email_sender=email_sender,
                curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
            )
            await module.ensure_storage_ready()
            yield module


def email(local_part: str) -> EmailAddress:
    return EmailAddress(f"{local_part}@example.org")


async def set_up_administrator(accounts: AccountsModule) -> User:
    return await accounts.first_administrator.set_up(
        SecretToken(SETUP_TOKEN),
        email=email("ada.admin"),
        password=PASSWORD,
        display_name=DisplayName("Ada Admin"),
    )


def principal_of(user: User) -> Principal:
    return Principal(user_id=user.id, account_role=user.account_role)


async def invite_and_accept(
    accounts: AccountsModule,
    inviter: User,
    local_part: str,
    *,
    project: Project | None = None,
    role: ProjectRole = ProjectRole.CONTRIBUTOR,
) -> User:
    issued = await accounts.invitations.invite(
        principal_of(inviter),
        InvitationTerms(
            email=email(local_part),
            account_role=AccountRole.MEMBER,
            membership=InvitedMembership(project.id, role) if project is not None else None,
        ),
    )
    await accounts.invitations.accept(
        issued.acceptance_token,
        password=PASSWORD,
        display_name=DisplayName(local_part.replace(".", " ").title()),
    )
    await accounts.email_outbox.wait_until_sent()
    sender = accounts.email_sender
    assert isinstance(sender, RecordingEmailSender)
    mail = next(
        mail
        for mail in reversed(sender.recorded)
        if mail.to == email(local_part).normalised
        and mail.template is EmailTemplate.EMAIL_VERIFICATION
    )
    verified = await accounts.registration.confirm_verification(
        SecretToken(parse_qs(urlsplit(mail.link).query)["token"][0])
    )
    return await accounts.users.approve(principal_of(inviter), verified.id)


async def create_project(accounts: AccountsModule, administrator: User, name: str) -> Project:
    return await accounts.projects.create(principal_of(administrator), ProjectName(name))


async def log_in(
    accounts: AccountsModule, user: User, transport: SessionTransport = SessionTransport.BEARER
) -> SecretToken:
    started = await accounts.sessions.log_in_with_password(
        PasswordCredentials(email=user.email, password=PASSWORD),
        transport,
        client_address=CLIENT_ADDRESS,
    )
    return started.token
