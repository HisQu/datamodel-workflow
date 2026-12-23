"""Helpers for accounts tests. All people, emails and names are fictional."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Final
from urllib.parse import parse_qs, urlsplit

from dmw.accounts import (
    AccountRole,
    AccountState,
    ClientAddress,
    DisplayName,
    EmailAddress,
    EmailTemplate,
    InvitationTerms,
    ItemKindName,
    Password,
    PasswordCredentials,
    Principal,
    ProjectName,
    ProjectRole,
    RecordingEmailSender,
    SecretToken,
    SessionTransport,
    SystemClock,
    build_accounts_module,
)
from dmw.accounts.domain.permission_sets import STARTER_GROUP_OF_ROLE
from dmw.content.public.project import CURATABLE_ITEM_KINDS
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.mongo_databases import disposable_mongo_url, leased_database
from tests.support import ROOMY_DATA_VOLUME, settings_with_local_configuration


def signal_acquire_attempt(
    permit: asyncio.Lock | asyncio.Semaphore, monkeypatch: pytest.MonkeyPatch
) -> tuple[asyncio.Event, asyncio.Event]:
    """Signal attempted and completed acquisition while preserving the real permit's semantics."""
    attempted = asyncio.Event()
    acquired = asyncio.Event()
    acquire = permit.acquire

    async def acquire_with_signal() -> bool:
        attempted.set()
        result = await acquire()
        acquired.set()
        return result

    monkeypatch.setattr(permit, "acquire", acquire_with_signal)
    return attempted, acquired


if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from datetime import datetime, timedelta
    from pathlib import Path

    import pytest

    from dmw.accounts import (
        AccountsModule,
        EmailSender,
        GroupId,
        Project,
        RenderedEmail,
        SystemGroup,
        User,
    )
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.data_volume import DataVolume
    from dmw.kernel.ids import ProjectId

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


class DeliveringEmailSender:
    """Stands in for Resend: a sender whose mail really leaves the server, kept for the test
    to read. Where mail is delivered, an email can be proven and invitations work as on a
    server with mail (F133)."""

    delivers = True

    def __init__(self) -> None:
        self.recorded: list[RenderedEmail] = []

    async def send(self, email: RenderedEmail) -> None:
        self.recorded.append(email)


class ControlledClock:
    """A `Clock` that moves only when told to. It starts at the real time: MongoDB's TTL
    indexes delete by the real time, so a fixed start in the past made every stored expiry
    overdue, and a pending link could vanish mid-test at the next TTL pass."""

    def __init__(self) -> None:
        self._now = SystemClock().now()

    def now(self) -> datetime:
        return self._now

    def advance(self, duration: timedelta) -> None:
        self._now += duration


def accounts_test_settings(
    tmp_path: Path,
    *,
    database_name: str,
    extra_configuration: str = "",
) -> DmwSettings:
    """Settings for the test MongoDB, with fast hashing and a setup token."""
    return settings_with_local_configuration(
        tmp_path,
        f"""
        [mongo]
        connection_url = "{disposable_mongo_url()}"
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
    extra_configuration: str = "",
    email_sender: EmailSender | None = None,
    data_volume: DataVolume = ROOMY_DATA_VOLUME,
) -> AsyncIterator[AccountsModule]:
    """The accounts module on a test database of its own, its storage ready, given back
    afterwards. `extra_configuration` is TOML inside `[accounts]` (see `accounts_test_settings`)."""
    with leased_database() as database_name:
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
                data_volume=data_volume,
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
    """A member invited by `inviter`, accepted and active; in `project`, through the invitation
    carrying the project's starter group of `role` (GS-5, GS-7)."""
    groups = (
        frozenset()
        if project is None
        else frozenset(
            {await project_group(accounts, inviter, project.id, STARTER_GROUP_OF_ROLE[role])}
        )
    )
    issued = await accounts.invitations.invite(
        principal_of(inviter),
        InvitationTerms(email=email(local_part), account_role=AccountRole.MEMBER, groups=groups),
    )
    accepted = await accounts.invitations.accept(
        issued.acceptance_token,
        password=PASSWORD,
        display_name=DisplayName(local_part.replace(".", " ").title()),
    )
    if accepted.user.state is AccountState.ACTIVE:
        # Where no mail is sent, the inviter vouches for the address: active at once (PP-D2).
        return accepted.user
    await accounts.email_outbox.wait_until_sent()
    sender = accounts.email_sender
    assert isinstance(sender, RecordingEmailSender | DeliveringEmailSender)
    mail = next(
        mail
        for mail in reversed(sender.recorded)
        if mail.to == email(local_part).normalised
        and mail.template is EmailTemplate.EMAIL_VERIFICATION
    )
    verified = await accounts.registration.confirm_verification(
        SecretToken(parse_qs(urlsplit(mail.link).query)["token"][0])
    )
    # Where mail is sent, confirming is all: an invited account waits for nobody (GS-7, PD-1).
    assert verified.state is AccountState.ACTIVE, verified.state
    return verified


async def create_project(accounts: AccountsModule, administrator: User, name: str) -> Project:
    return await accounts.projects.create(principal_of(administrator), ProjectName(name))


async def project_group(
    accounts: AccountsModule, viewer: User, project_id: ProjectId, system: SystemGroup
) -> GroupId:
    """The project's starter group `system` (GS-5), as its access list names it to `viewer`."""
    view = await accounts.access_lists.project_list(principal_of(viewer), project_id)
    (group_id,) = (listed.group.id for listed in view.access.groups if listed.system is system)
    return group_id


async def join_project_group(
    accounts: AccountsModule, actor: User, project_id: ProjectId, system: SystemGroup, person: User
) -> None:
    """Put `person` into the project's starter group `system`, as `actor` (people join a project
    through its groups, permissions revision 3)."""
    group_id = await project_group(accounts, actor, project_id, system)
    await accounts.group_members.add_member(principal_of(actor), group_id, person.id)


async def log_in(
    accounts: AccountsModule, user: User, transport: SessionTransport = SessionTransport.BEARER
) -> SecretToken:
    started = await accounts.sessions.log_in_with_password(
        PasswordCredentials(email=user.email, password=PASSWORD),
        transport,
        client_address=CLIENT_ADDRESS,
    )
    return started.token
