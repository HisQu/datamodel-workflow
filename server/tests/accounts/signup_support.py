"""Helpers for the sign-up tests (Q-36): a module on a `test_signup_` database whose
`none` mail adapter keeps what it would have sent. All people and emails are fictional."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Final
from urllib.parse import parse_qs, urlsplit

from dmw.accounts import (
    ClientAddress,
    DisplayName,
    EmailTemplate,
    MessageLocale,
    RecordingEmailSender,
    Registration,
    SecretToken,
    build_accounts_module,
)
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import PASSWORD, accounts_test_settings, disposable_test_database
from tests.content.mongo_support import SIGNUP_TEST_DATABASE_PREFIX

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.accounts import AccountsModule, EmailAddress, RenderedEmail
    from tests.accounts.support import ControlledClock

CLIENT_ADDRESS: Final = ClientAddress("192.0.2.10")
"""From the documentation range: no real client."""


@asynccontextmanager
async def signup_accounts(
    tmp_path: Path, clock: ControlledClock, *, self_registration: str = "with_approval"
) -> AsyncIterator[AccountsModule]:
    with disposable_test_database(SIGNUP_TEST_DATABASE_PREFIX) as database_name:
        settings = accounts_test_settings(
            tmp_path,
            database_name=database_name,
            extra_configuration=f'self_registration = "{self_registration}"',
        )
        async with open_mongo_database_connection(settings.mongo) as connection:
            module = build_accounts_module(
                connection,
                settings.accounts,
                connector_hub=settings.threads.connector_hub,
                clock=clock,
                events=EventBus(),
            )
            await module.ensure_storage_ready()
            yield module


async def sent_emails(accounts: AccountsModule) -> tuple[RenderedEmail, ...]:
    """What the `none` adapter kept, once the outbox is done."""
    await accounts.email_outbox.wait_until_sent()
    sender = accounts.email_sender
    assert isinstance(sender, RecordingEmailSender)
    return sender.recorded


async def last_email(accounts: AccountsModule, template: EmailTemplate) -> RenderedEmail:
    matching = [mail for mail in await sent_emails(accounts) if mail.template is template]
    assert matching, f"no {template} mail"
    return matching[-1]


def token_in(mail: RenderedEmail) -> SecretToken:
    return SecretToken(parse_qs(urlsplit(mail.link).query)["token"][0])


async def register(accounts: AccountsModule, address: EmailAddress, name: str = "Bo Reg") -> None:
    await accounts.registration.register(
        Registration(
            email=address,
            password=PASSWORD,
            display_name=DisplayName(name),
            locale=MessageLocale.ENGLISH,
        ),
        CLIENT_ADDRESS,
    )
