"""Spec: seed-format / ADR-0027 provisional: historical actors match verified email
only; unmatched actors become passwordless invited members without project powers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AccountRole,
    AccountState,
    DisplayName,
    EmailTemplate,
    InvitationTerms,
    PasswordCredentials,
    SessionTransport,
    build_accounts_module,
)
from dmw.accounts.persistence.users import USERS_COLLECTION_NAME
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.signup_support import last_email, register, signup_accounts, token_in
from tests.accounts.support import (
    CLIENT_ADDRESS,
    PASSWORD,
    TEST_CURATABLE_ITEM_KINDS,
    email,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import AccountsModule
    from dmw.kernel.config import DmwSettings
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_seed_actors_match_verified_accounts_and_invite_unknown_people(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        admin = principal_of(await set_up_administrator(accounts))
        await register(accounts, email("verified.actor"))
        verified = await accounts.registration.confirm_verification(
            token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        )
        matched = await accounts.seed_accounts.resolve(
            admin,
            email=email("verified.actor"),
            display_name=DisplayName("Source name"),
            source_email_verified=True,
        )
        assert matched is not None
        assert matched.id == verified.id
        assert matched.display_name.text != "Source name"
        invited = await accounts.seed_accounts.resolve(
            admin,
            email=email("invited.actor"),
            display_name=DisplayName("Invited Actor"),
            source_email_verified=True,
        )
        assert invited is not None
        assert invited.state is AccountState.PENDING_VERIFICATION
        assert invited.invited
        assert not invited.email_verified
        again = await accounts.seed_accounts.resolve(
            admin,
            email=email("invited.actor"),
            display_name=DisplayName("Other name"),
            source_email_verified=True,
        )
        assert again is not None
        assert again.id == invited.id
        assert await accounts.projects.list_visible(principal_of(invited)) == []
        with pytest.raises(DmwError) as login:
            await accounts.sessions.log_in_with_password(
                PasswordCredentials(email=invited.email, password=PASSWORD),
                SessionTransport.BEARER,
                client_address=CLIENT_ADDRESS,
            )
        assert login.value.code is ErrorCode.INVALID_CREDENTIALS


async def test_active_without_verified_email_never_matches_a_seed_actor(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        first = await set_up_administrator(accounts)
        unresolved = await accounts.seed_accounts.resolve(
            principal_of(first),
            email=first.email,
            display_name=first.display_name,
            source_email_verified=True,
        )
        assert unresolved is None
        assert len(await accounts.users.list_users(principal_of(first))) == 1
        await accounts.registration.mark_email_verified(first)
        matched = await accounts.seed_accounts.existing_actor(
            email=first.email, source_email_verified=True
        )
        assert matched is not None
        assert matched.id == first.id


async def test_legacy_email_proof_backfills_only_recorded_self_verification(
    mongo_accounts_settings: DmwSettings,
    clock: ControlledClock,
) -> None:
    """Spec: owner clarification: backfill truthful recorded paths, never all active users."""
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:

        def module() -> AccountsModule:
            return build_accounts_module(
                connection,
                mongo_accounts_settings.accounts,
                connector_hub=mongo_accounts_settings.threads.connector_hub,
                clock=clock,
                events=EventBus(),
                curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
            )

        accounts = module()
        await accounts.ensure_storage_ready()
        first = await set_up_administrator(accounts)
        admin = principal_of(first)
        verified = await accounts.seed_accounts.resolve(
            admin,
            email=email("old.verified"),
            display_name=DisplayName("Verified Actor"),
            source_email_verified=True,
        )
        unverified = await accounts.seed_accounts.resolve(
            admin,
            email=email("old.approved"),
            display_name=DisplayName("Approved Actor"),
            source_email_verified=True,
        )
        assert verified is not None
        assert unverified is not None
        await accounts.registration.mark_email_verified(verified)
        await accounts.users.approve(admin, unverified.id)
        await connection.document_collection(USERS_COLLECTION_NAME).update_one(
            {"_id": verified.id.value}, {"$unset": {"email_verified": ""}}
        )
        rebuilt = module()
        await rebuilt.ensure_storage_ready()
        users = {u.id: u for u in await rebuilt.users.list_users(admin)}
        assert users[verified.id].email_verified
        assert not users[unverified.id].email_verified
        assert not users[first.id].email_verified


@pytest.mark.parametrize("invite_before_seed", [False, True])
async def test_invitation_acceptance_claims_the_seed_account_without_creating_another(
    tmp_path: Path,
    clock: ControlledClock,
    *,
    invite_before_seed: bool,
) -> None:
    """Spec: invited historical actors can accept a normal invitation with the same ID."""
    async with signup_accounts(tmp_path, clock) as accounts:
        admin = principal_of(await set_up_administrator(accounts))
        terms = InvitationTerms(
            email=email("historian"), account_role=AccountRole.MEMBER, membership=None
        )
        before = await accounts.invitations.invite(admin, terms) if invite_before_seed else None
        actor = await accounts.seed_accounts.resolve(
            admin,
            email=terms.email,
            display_name=DisplayName("Historical name"),
            source_email_verified=True,
        )
        assert actor is not None
        issued = before or await accounts.invitations.invite(admin, terms)
        accepted = await accounts.invitations.accept(
            issued.acceptance_token,
            password=PASSWORD,
            display_name=DisplayName("The real historian"),
        )
        assert accepted.user.id == actor.id
        assert not accepted.user.invited
        assert len(await accounts.users.list_users(admin)) == 2


async def test_normal_signup_claims_a_passwordless_seed_actor_and_requires_verification(
    tmp_path: Path,
    clock: ControlledClock,
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        admin = principal_of(await set_up_administrator(accounts))
        actor = await accounts.seed_accounts.resolve(
            admin,
            email=email("signup.actor"),
            display_name=DisplayName("Historical actor"),
            source_email_verified=True,
        )
        assert actor is not None
        await register(accounts, actor.email, "Actual account owner")
        verified = await accounts.registration.confirm_verification(
            token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        )
        assert verified.id == actor.id
        assert verified.state is AccountState.PENDING_APPROVAL
        assert not verified.invited
        await accounts.users.approve(admin, verified.id)
        session = await accounts.sessions.log_in_with_password(
            PasswordCredentials(email=actor.email, password=PASSWORD),
            SessionTransport.BEARER,
            client_address=CLIENT_ADDRESS,
        )
        assert session.user.id == actor.id
        assert len(await accounts.users.list_users(admin)) == 2
