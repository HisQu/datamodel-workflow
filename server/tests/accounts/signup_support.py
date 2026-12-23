"""Helpers for the sign-up tests (Q-36): a module on a `test_signup_` database whose
`none` mail adapter keeps what it would have sent. All people and emails are fictional."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

from dmw.accounts import (
    AccountState,
    DisplayName,
    EmailTemplate,
    MessageLocale,
    RecordingEmailSender,
    Registration,
    SecretToken,
)
from dmw.accounts.persistence.users import USERS_COLLECTION_NAME, UserRepository
from dmw.kernel.config import load_settings
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    CLIENT_ADDRESS,
    PASSWORD,
    DeliveringEmailSender,
    email,
    open_test_accounts,
)
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.accounts import (
        AccountsModule,
        EmailAddress,
        EmailSender,
        Principal,
        RenderedEmail,
        User,
    )
    from dmw.kernel.data_volume import DataVolume
    from tests.accounts.support import ControlledClock

"""From the documentation range: no real client."""


@asynccontextmanager
async def signup_accounts(
    tmp_path: Path,
    clock: ControlledClock,
    *,
    self_registration: str = "with_approval",
    email_sender: EmailSender | None = None,
    data_volume: DataVolume = ROOMY_DATA_VOLUME,
) -> AsyncIterator[AccountsModule]:
    """`email_sender`: a `DeliveringEmailSender` for a server that sends mail."""
    approval = "none" if self_registration == "open" else "required"
    async with open_test_accounts(
        tmp_path,
        clock,
        extra_configuration=(
            f'self_registration = "{self_registration}"\n'
            f'[accounts.sign_up]\napproval = "{approval}"'
        ),
        email_sender=email_sender,
        data_volume=data_volume,
    ) as module:
        yield module


async def sent_emails(accounts: AccountsModule) -> tuple[RenderedEmail, ...]:
    """What the `none` adapter, or a delivering stand-in, kept once the outbox is done."""
    await accounts.email_outbox.wait_until_sent()
    sender = accounts.email_sender
    assert isinstance(sender, RecordingEmailSender | DeliveringEmailSender)
    return tuple(sender.recorded)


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


async def placeholder_in(
    accounts: AccountsModule,
    admin: Principal,
    state: str,
    *,
    legacy_configuration: Path | None = None,
) -> User:
    """A seed placeholder, optionally verified or stored as an old approved placeholder.
    New administrator decisions cannot create the legacy approved state.
    """
    actor = await accounts.seed_accounts.resolve(
        admin,
        email=email("placeholder.actor"),
        display_name=DisplayName("Historical actor"),
        source_email_verified=True,
    )
    assert actor is not None
    if state == "approved_unverified":
        assert legacy_configuration is not None
        settings = load_settings(local_configuration_file=legacy_configuration)
        async with open_mongo_database_connection(settings.mongo) as connection:
            users = UserRepository(connection.document_collection(USERS_COLLECTION_NAME))
            changed = await users.change_state(
                actor.id, expected=actor.state, target=AccountState.ACTIVE
            )
        assert changed is not None
        await accounts.permission_history.account_changed(changed, actor.state, actor=admin.user_id)
        actor = changed
    elif state == "verified":
        await accounts.registration.request_verification(actor.email, CLIENT_ADDRESS)
        actor = await accounts.registration.confirm_verification(
            token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        )
    return actor
