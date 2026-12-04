"""Spec: seed-format review rounds: an email proof never passes to a credential set after
the link was issued. A claim and a reset each start the next credential generation;
verification and reset links carry the generation they were issued at and are checked
against it in the same write as the proof. Fictional people only.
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
)
from dmw.accounts.persistence.email_tokens import EmailTokenRepository
from dmw.accounts.persistence.users import UserRepository
from dmw.accounts.services.email_links import EmailTokenIssuer
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.accounts.signup_support import (
    last_email,
    placeholder_in,
    register,
    signup_accounts,
    token_in,
)
from tests.accounts.support import (
    CLIENT_ADDRESS,
    PASSWORD,
    DeliveringEmailSender,
    email,
    principal_of,
    set_up_administrator,
)
from tests.mongo_databases import run_ttl_pass

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import AccountsModule, Principal, SecretToken, User
    from dmw.accounts.domain.credentials import TokenDigest
    from dmw.accounts.domain.email_tokens import EmailToken
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

OWNER_PASSWORD = Password("the placeholder owner's fictional passphrase")


async def _invited_placeholder(
    accounts: AccountsModule, admin: Principal
) -> tuple[User, SecretToken]:
    """A pending seed placeholder and an invitation token for its email."""
    actor = await placeholder_in(accounts, admin, "pending")
    issued = await accounts.invitations.invite(
        admin, InvitationTerms(email=actor.email, account_role=AccountRole.MEMBER)
    )
    return actor, issued.acceptance_token


async def _link_for(accounts: AccountsModule, actor: User, purpose: str) -> SecretToken:
    """A fresh link of `purpose` mailed to the placeholder's owner: a verification link it
    asked for, or the reset link a sign-up with its email sends."""
    if purpose == "verify":
        await accounts.registration.request_verification(actor.email, CLIENT_ADDRESS)
        return token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
    await register(accounts, actor.email, "The owner")
    return token_in(await last_email(accounts, EmailTemplate.PASSWORD_RESET))


async def _confirm(accounts: AccountsModule, link: SecretToken, purpose: str) -> None:
    if purpose == "verify":
        await accounts.registration.confirm_verification(link)
    else:
        await accounts.password_resets.confirm(link, OWNER_PASSWORD)


async def _account(accounts: AccountsModule, admin: Principal, actor: User) -> User:
    (account,) = [u for u in await accounts.users.list_users(admin) if u.id == actor.id]
    return account


async def _owner_password_works(accounts: AccountsModule, actor: User) -> bool:
    """Whether the owner's reset password is the account's password now: a pending account
    still answers `ACCOUNT_PENDING` for the right one."""
    try:
        await accounts.sessions.log_in_with_password(
            PasswordCredentials(email=actor.email, password=OWNER_PASSWORD),
            SessionTransport.BEARER,
            client_address=CLIENT_ADDRESS,
        )
    except DmwError as error:
        return error.code is not ErrorCode.INVALID_CREDENTIALS
    return True


@pytest.mark.parametrize("claim_after", ["link_checked", "proof_written"])
async def test_an_email_proof_never_carries_across_an_invitation_claim(
    tmp_path: Path, clock: ControlledClock, monkeypatch: pytest.MonkeyPatch, *, claim_after: str
) -> None:
    """Spec: second review of the seed format: the placeholder's owner confirms a verification
    link while an invitation holder claims the placeholder. Whichever comes first, the claimed
    account is never verified or activated by the owner's link. With mail sent, as proving an
    email needs; without it, an administrator's invitation is the activation (F133)."""
    async with signup_accounts(
        tmp_path, clock, self_registration="open", email_sender=DeliveringEmailSender()
    ) as accounts:
        admin = principal_of(await set_up_administrator(accounts))
        actor = await placeholder_in(accounts, admin, "pending")
        issued = await accounts.invitations.invite(
            admin,
            InvitationTerms(email=actor.email, account_role=AccountRole.MEMBER),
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
            (EmailTokenIssuer, "check")
            if claim_after == "link_checked"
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
        if claim_after == "link_checked":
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


@pytest.mark.parametrize("purpose", ["verify", "reset"])
async def test_a_link_issued_just_before_a_claim_never_proves_the_claim(
    tmp_path: Path, clock: ControlledClock, monkeypatch: pytest.MonkeyPatch, *, purpose: str
) -> None:
    """Spec: orchestrator decision after the second review: the millisecond window. A link
    is issued for the placeholder right before the claim's write and used right after it,
    before the claim mails its own verification link. It neither verifies nor sets a
    password on the claimed account. With mail sent, as proving an email needs."""
    async with signup_accounts(
        tmp_path, clock, self_registration="open", email_sender=DeliveringEmailSender()
    ) as accounts:
        admin = principal_of(await set_up_administrator(accounts))
        actor, invitation = await _invited_placeholder(accounts, admin)
        original = UserRepository.claim_invited
        outcomes: list[DmwError | None] = []

        async def link_around_the_claim(
            self: UserRepository, *args: object, **kwargs: object
        ) -> object:
            link = await _link_for(accounts, actor, purpose)
            claimed = await original(self, *args, **kwargs)  # type: ignore[arg-type]
            try:
                await _confirm(accounts, link, purpose)
            except DmwError as error:
                outcomes.append(error)
            else:
                outcomes.append(None)
            return claimed

        monkeypatch.setattr(UserRepository, "claim_invited", link_around_the_claim)
        await accounts.invitations.accept(
            invitation, password=PASSWORD, display_name=DisplayName("Holder")
        )
        monkeypatch.undo()

        (refused,) = outcomes
        assert refused is not None
        assert refused.code is ErrorCode.EMAIL_LINK_INVALID
        claimed = await _account(accounts, admin, actor)
        assert not claimed.invited
        assert not claimed.email_verified
        assert claimed.state is AccountState.PENDING_VERIFICATION
        assert not await _owner_password_works(accounts, actor)


@pytest.mark.parametrize("credential_since", [False, True])
async def test_a_link_issued_before_generations_existed_counts_as_the_initial_one(
    tmp_path: Path,
    clock: ControlledClock,
    monkeypatch: pytest.MonkeyPatch,
    *,
    credential_since: bool,
) -> None:
    """Spec: orchestrator decision: links already in mailboxes keep working while the
    account's credential generation is still the initial one, and only then."""
    async with signup_accounts(tmp_path, clock) as accounts:
        admin = principal_of(await set_up_administrator(accounts))
        actor, invitation = await _invited_placeholder(accounts, admin)
        original = EmailTokenRepository.insert

        async def without_generation(
            self: EmailTokenRepository, token: EmailToken, digest: TokenDigest
        ) -> None:
            """Store the token as a server before credential generations did."""
            await original(self, token, digest)
            await self._collection.update_one(
                {"_id": token.id.value}, {"$unset": {"credential_generation": ""}}
            )

        with monkeypatch.context() as old_server:
            old_server.setattr(EmailTokenRepository, "insert", without_generation)
            link = await _link_for(accounts, actor, "reset")
        if credential_since:
            await accounts.invitations.accept(
                invitation, password=PASSWORD, display_name=DisplayName("Holder")
            )
            with pytest.raises(DmwError) as refused:
                await _confirm(accounts, link, "reset")
            assert refused.value.code is ErrorCode.EMAIL_LINK_INVALID
            assert not await _owner_password_works(accounts, actor)
        else:
            await _confirm(accounts, link, "reset")
            owned = await _account(accounts, admin, actor)
            assert owned.email_verified
            assert not owned.invited
            assert await _owner_password_works(accounts, actor)


async def test_a_proof_that_keeps_losing_its_write_leaves_the_link_to_try_again(
    tmp_path: Path, clock: ControlledClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: orchestrator decision: verification retries a bounded number of times, then
    answers `EMAIL_LINK_CONFLICT`. The link is still unused, so trying it again works, also
    after MongoDB's TTL housekeeping passed (it deletes only what expired by the real time)."""
    async with signup_accounts(tmp_path, clock) as accounts:
        await register(accounts, email("busy.account"))
        link = token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        attempts: list[object] = []

        async def always_missed(_self: UserRepository, *args: object, **_kwargs: object) -> None:
            attempts.append(args)

        with monkeypatch.context() as contended:
            contended.setattr(UserRepository, "mark_email_verified", always_missed)
            with pytest.raises(DmwError) as conflict:
                await accounts.registration.confirm_verification(link)
        assert conflict.value.code is ErrorCode.EMAIL_LINK_CONFLICT
        assert len(attempts) == 3
        run_ttl_pass()
        verified = await accounts.registration.confirm_verification(link)
        assert verified.email_verified
        assert verified.state is AccountState.PENDING_APPROVAL
