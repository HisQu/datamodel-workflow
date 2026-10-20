"""Helpers for the sign-up tests (Q-36): a module on a `test_signup_` database whose
`none` mail adapter keeps what it would have sent. All people and emails are fictional."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

from dmw.accounts import (
    DisplayName,
    EmailTemplate,
    MessageLocale,
    RecordingEmailSender,
    Registration,
    SecretToken,
)
from tests.accounts.support import CLIENT_ADDRESS, PASSWORD, open_test_accounts
from tests.content.mongo_support import SIGNUP_TEST_DATABASE_PREFIX

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.accounts import AccountsModule, EmailAddress, RenderedEmail
    from tests.accounts.support import ControlledClock

"""From the documentation range: no real client."""


@asynccontextmanager
async def signup_accounts(
    tmp_path: Path, clock: ControlledClock, *, self_registration: str = "with_approval"
) -> AsyncIterator[AccountsModule]:
    approval = "none" if self_registration == "open" else "required"
    async with open_test_accounts(
        tmp_path,
        clock,
        database_prefix=SIGNUP_TEST_DATABASE_PREFIX,
        extra_configuration=(
            f'self_registration = "{self_registration}"\n'
            f'[accounts.sign_up]\napproval = "{approval}"'
        ),
    ) as module:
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
