"""Users: who someone is, their account role and whether their account is active."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.credentials import PasswordHash
    from dmw.accounts.domain.values import DisplayName, EmailAddress
    from dmw.kernel.ids import UserId


class AccountRole(StrEnum):
    """`administrator`: manages accounts and creates projects. `member`: everyone else."""

    ADMINISTRATOR = "administrator"
    MEMBER = "member"

    @property
    def lists_every_project(self) -> bool:
        """Whether the account's project list holds every active project, not only those its
        groups let it view: so an empty list means there is no project yet."""
        return self is AccountRole.ADMINISTRATOR


class AccountKind(StrEnum):
    """Who an account is. `installation`: the installation itself, which owns the DMW project
    and its library (ADR-0037 D1). It has no password, shows in no user list and is never
    disabled; it authenticates only in process."""

    PERSON = "person"
    INSTALLATION = "installation"


class AccountState(StrEnum):
    PENDING_VERIFICATION = "pending_verification"
    """Registered by its owner; the email is not proven yet."""
    PENDING_APPROVAL = "pending_approval"
    """The email is proven; an administrator decides."""
    ACTIVE = "active"
    DISABLED = "disabled"
    REJECTED = "rejected"
    """An administrator turned the registration down. The record stays, so the email
    cannot simply register again."""


class AccountEvent(StrEnum):
    VERIFY_EMAIL = "verify_email"
    """The owner used the link sent to the email (or a password reset link)."""
    VERIFY_EMAIL_OPEN = "verify_email_open"
    """As `VERIFY_EMAIL`, where the account needs no approval: self-registration needs none,
    or an account administrator's invitation made the account (F133)."""
    APPROVE = "approve"
    APPROVE_UNVERIFIED = "approve_unverified"
    """An administrator vouches for an email nobody can verify, by approving it or by having
    invited it (F133). Allowed only where the server sends no mail
    (`accounts.email.sender = "none"`); the services enforce that."""
    REJECT = "reject"
    DISABLE = "disable"
    ENABLE = "enable"


ACCOUNT_STATE_MACHINE: Final = StateMachine[AccountState, AccountEvent](
    name="account",
    transitions=[
        Transition(
            AccountState.PENDING_VERIFICATION,
            AccountEvent.VERIFY_EMAIL,
            AccountState.PENDING_APPROVAL,
        ),
        Transition(
            AccountState.PENDING_VERIFICATION, AccountEvent.VERIFY_EMAIL_OPEN, AccountState.ACTIVE
        ),
        Transition(AccountState.PENDING_APPROVAL, AccountEvent.APPROVE, AccountState.ACTIVE),
        Transition(
            AccountState.PENDING_VERIFICATION, AccountEvent.APPROVE_UNVERIFIED, AccountState.ACTIVE
        ),
        Transition(AccountState.PENDING_VERIFICATION, AccountEvent.REJECT, AccountState.REJECTED),
        Transition(AccountState.PENDING_APPROVAL, AccountEvent.REJECT, AccountState.REJECTED),
        Transition(AccountState.ACTIVE, AccountEvent.DISABLE, AccountState.DISABLED),
        Transition(AccountState.DISABLED, AccountEvent.ENABLE, AccountState.ACTIVE),
    ],
)

PENDING_ACCOUNT_STATES: Final = frozenset(
    {AccountState.PENDING_VERIFICATION, AccountState.PENDING_APPROVAL}
)


class AccountWait(StrEnum):
    """What a pending account waits for now, said plainly to its owner and to administrators
    (F133: "communicate clearly what things are waiting for")."""

    CONFIRM_EMAIL = "confirm_email"
    """Its owner uses the link mailed to them; then the account is active."""
    CONFIRM_EMAIL_THEN_APPROVAL = "confirm_email_then_approval"
    """Its owner uses the link mailed to them; then an administrator decides."""
    APPROVAL = "approval"
    """An administrator decides: the email is proven, or nobody can prove it, since the
    server sends no mail."""


def account_wait(state: AccountState, *, mail_delivered: bool, needs_approval: bool) -> AccountWait:
    """What a pending account in `state` waits for. Raises for an account that isn't pending."""
    if state is AccountState.PENDING_APPROVAL or (
        state is AccountState.PENDING_VERIFICATION and not mail_delivered
    ):
        return AccountWait.APPROVAL
    if state is AccountState.PENDING_VERIFICATION:
        return (
            AccountWait.CONFIRM_EMAIL_THEN_APPROVAL if needs_approval else AccountWait.CONFIRM_EMAIL
        )
    raise DmwError(ErrorCode.INTERNAL_ERROR, f"An account in state '{state}' waits for nothing.")


RESETTABLE_STATES: Final = frozenset({AccountState.ACTIVE, *PENDING_ACCOUNT_STATES})
"""Disabled and rejected accounts get no reset link: a new password would not let them in."""

INITIAL_CREDENTIAL_GENERATION: Final = 0


class MessageLocale(StrEnum):
    """The language of the mails a user gets. English is the fallback."""

    ENGLISH = "en"
    GERMAN = "de"


@dataclass(frozen=True, slots=True, kw_only=True)
class User:
    """A user as others may see them. The password hash is not part of it."""

    id: UserId
    email: EmailAddress
    display_name: DisplayName
    account_role: AccountRole
    state: AccountState
    created_at: datetime
    locale: MessageLocale = MessageLocale.ENGLISH
    notify_sign_ups: bool = False
    email_verified: bool = False
    """Explicit email-link proof. Older accounts have unknown proof, even if active."""
    invited: bool = False
    """A seed's passwordless historical actor; no membership or login is granted."""
    credential_generation: int = INITIAL_CREDENTIAL_GENERATION
    """Counts the credentials set so far: a claim or a reset each add one, in the same
    write. Email links carry the count they were issued at and prove nothing after it."""
    kind: AccountKind = AccountKind.PERSON

    @property
    def may_hold_credential(self) -> bool:
        """Whether the account can be given anything that lets its holder act as it, and be
        acted for by it: a password, an email link, a token, a paired PC, an app sign-in. Every
        service that accepts one asks this, sessions included, and so do the mails of a reset
        and a sign-up. Whatever else gives one out needs a session of the account, or serves
        persons or pending accounts only. The installation's own account never does: its one
        session is opened in process (ADR-0037 D1)."""
        return self.kind is not AccountKind.INSTALLATION

    @property
    def accepts_credential(self) -> bool:
        """Whether a token, PC or app sign-in of the account counts now: it is active too."""
        return self.state is AccountState.ACTIVE and self.may_hold_credential


@dataclass(frozen=True, slots=True, kw_only=True)
class UserCredentials:
    """A user with their password hash. Only authentication sees this."""

    user: User
    password_hash: PasswordHash
