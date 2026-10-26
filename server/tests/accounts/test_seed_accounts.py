"""Spec: seed-format / ADR-0027 provisional: historical actors match verified email
only; unmatched actors become passwordless invited members without project powers.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AccountRole,
    AccountState,
    DisplayName,
    EmailTemplate,
    InvitationTerms,
    Password,
    PasswordCredentials,
    SessionTransport,
    build_accounts_module,
)
from dmw.accounts.persistence.users import USERS_COLLECTION_NAME, UserRepository
from dmw.accounts.services.email_links import EmailTokenIssuer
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

    from dmw.accounts import AccountsModule, Principal, User
    from dmw.kernel.config import DmwSettings
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

OWNER_PASSWORD = Password("the placeholder owner's fictional passphrase")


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


async def _placeholder_in(accounts: AccountsModule, admin: Principal, state: str) -> User:
    """A seed placeholder, moved the way an installation can move it before its owner signs up:
    approved unverified on a no-mail install, or verified by its owner's verification link."""
    actor = await accounts.seed_accounts.resolve(
        admin,
        email=email("placeholder.actor"),
        display_name=DisplayName("Historical actor"),
        source_email_verified=True,
    )
    assert actor is not None
    if state == "approved_unverified":
        actor = await accounts.users.approve(admin, actor.id)
    elif state == "verified":
        await accounts.registration.request_verification(actor.email, CLIENT_ADDRESS)
        actor = await accounts.registration.confirm_verification(
            token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        )
    return actor


@pytest.mark.parametrize(
    ("self_registration", "state", "expected_state"),
    [
        ("with_approval", "pending", AccountState.PENDING_VERIFICATION),
        ("with_approval", "approved_unverified", AccountState.ACTIVE),
        ("with_approval", "verified", AccountState.PENDING_APPROVAL),
        ("open", "verified", AccountState.ACTIVE),
    ],
)
async def test_signup_never_takes_over_a_seed_placeholder_but_a_reset_link_proves_it(
    tmp_path: Path,
    clock: ControlledClock,
    *,
    self_registration: str,
    state: str,
    expected_state: AccountState,
) -> None:
    """Spec: review of 36e1f832: proof first, then the credential. A stranger signing up with
    a placeholder's email gets no access and changes nothing; only the reset link mailed to
    that address sets a password, clears the placeholder and verifies the email."""
    async with signup_accounts(tmp_path, clock, self_registration=self_registration) as accounts:
        admin = principal_of(await set_up_administrator(accounts))
        actor = await _placeholder_in(accounts, admin, state)
        assert actor.state is expected_state
        await register(accounts, actor.email, "A stranger")
        (unchanged,) = [u for u in await accounts.users.list_users(admin) if u.id == actor.id]
        assert unchanged == actor
        with pytest.raises(DmwError) as login:
            await accounts.sessions.log_in_with_password(
                PasswordCredentials(email=actor.email, password=PASSWORD),
                SessionTransport.BEARER,
                client_address=CLIENT_ADDRESS,
            )
        assert login.value.code is ErrorCode.INVALID_CREDENTIALS

        reset = await last_email(accounts, EmailTemplate.PASSWORD_RESET)
        assert reset.to == actor.email.normalised
        await accounts.password_resets.confirm(token_in(reset), OWNER_PASSWORD)
        (owned,) = [u for u in await accounts.users.list_users(admin) if u.id == actor.id]
        assert not owned.invited
        assert owned.email_verified
        assert owned.display_name == actor.display_name
        if owned.state is AccountState.PENDING_APPROVAL:
            owned = await accounts.users.approve(admin, owned.id)
        session = await accounts.sessions.log_in_with_password(
            PasswordCredentials(email=actor.email, password=OWNER_PASSWORD),
            SessionTransport.BEARER,
            client_address=CLIENT_ADDRESS,
        )
        assert session.user.id == actor.id
        assert len(await accounts.users.list_users(admin)) == 2


async def test_invitations_claim_only_an_unverified_pending_placeholder(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """Spec: review of 36e1f832: an invitation token proves nothing about the email, so it
    cannot take over a placeholder that was approved meanwhile."""
    async with signup_accounts(tmp_path, clock) as accounts:
        admin = principal_of(await set_up_administrator(accounts))
        terms = InvitationTerms(
            email=email("placeholder.actor"), account_role=AccountRole.MEMBER, membership=None
        )
        issued = await accounts.invitations.invite(admin, terms)
        actor = await _placeholder_in(accounts, admin, "approved_unverified")
        with pytest.raises(DmwError) as accepted:
            await accounts.invitations.accept(
                issued.acceptance_token, password=PASSWORD, display_name=DisplayName("A stranger")
            )
        assert accepted.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
        with pytest.raises(DmwError) as invited:
            await accounts.invitations.invite(admin, terms)
        assert invited.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
        (unchanged,) = [u for u in await accounts.users.list_users(admin) if u.id == actor.id]
        assert unchanged == actor


@pytest.mark.parametrize("claim_after", ["link_used", "proof_written"])
async def test_an_email_proof_never_carries_across_an_invitation_claim(
    tmp_path: Path, clock: ControlledClock, monkeypatch: pytest.MonkeyPatch, *, claim_after: str
) -> None:
    """Spec: second review of the seed format: the placeholder's owner confirms a verification
    link while an invitation holder claims the placeholder. Whichever comes first, the claimed
    account is never verified or activated by the owner's link."""
    async with signup_accounts(tmp_path, clock, self_registration="open") as accounts:
        admin = principal_of(await set_up_administrator(accounts))
        actor = await _placeholder_in(accounts, admin, "pending")
        issued = await accounts.invitations.invite(
            admin,
            InvitationTerms(email=actor.email, account_role=AccountRole.MEMBER, membership=None),
        )
        await accounts.registration.request_verification(actor.email, CLIENT_ADDRESS)
        link = token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        claims: list[DmwError | None] = []

        async def claim() -> None:
            try:
                await accounts.invitations.accept(
                    issued.acceptance_token, password=PASSWORD, display_name=DisplayName("Holder")
                )
            except DmwError as error:
                claims.append(error)
            else:
                claims.append(None)

        hooked_class, hooked_name = (
            (EmailTokenIssuer, "use")
            if claim_after == "link_used"
            else (UserRepository, "mark_email_verified")
        )
        original = getattr(hooked_class, hooked_name)

        async def claim_meanwhile(self: object, *args: object, **kwargs: object) -> object:
            result = await original(self, *args, **kwargs)
            if not claims:
                await claim()
            return result

        monkeypatch.setattr(hooked_class, hooked_name, claim_meanwhile)
        with contextlib.suppress(DmwError):
            await accounts.registration.confirm_verification(link)
        monkeypatch.undo()

        (account,) = [u for u in await accounts.users.list_users(admin) if u.id == actor.id]
        if claim_after == "link_used":
            assert claims == [None]
            assert not account.invited
            assert not account.email_verified
            assert account.state is AccountState.PENDING_VERIFICATION
        else:
            (refused,) = claims
            assert refused is not None
            assert refused.code is ErrorCode.RESOURCE_ALREADY_EXISTS
            assert account.invited
            assert account.state is AccountState.ACTIVE
        with pytest.raises(DmwError):
            await accounts.sessions.log_in_with_password(
                PasswordCredentials(email=actor.email, password=PASSWORD),
                SessionTransport.BEARER,
                client_address=CLIENT_ADDRESS,
            )
