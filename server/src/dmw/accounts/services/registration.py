"""Self-registration and email verification, as in v1 (Q-36), with administrator approval.

`pending_verification → pending_approval → active` (or straight to `active` when
`sign_up.approval` is `none`, or an account administrator's invitation made the account,
F133). Invitations use the same lifecycle.

No answer reveals whether an email has an account: registering with a taken email sends
its owner an "account exists" mail and answers like a new registration, after hashing the
password all the same, so it also takes as long. A seed's passwordless placeholder gets a
password-reset link instead; a sign-up never sets its password or name.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.email_tokens import EmailTokenPurpose
from dmw.accounts.domain.users import (
    ACCOUNT_STATE_MACHINE,
    RESETTABLE_STATES,
    AccountEvent,
    AccountRole,
    AccountState,
    User,
)
from dmw.accounts.email.messages import EmailTemplate, OutgoingEmail
from dmw.accounts.persistence.ports.identity import AccountInsert
from dmw.accounts.services.account_capacity import COUNTED_ACCOUNT_STATES
from dmw.accounts.services.email_links import APP_START_PAGE, SIGN_IN_PAGE, email_link_invalid
from dmw.accounts.services.shared_lookups import existing_user
from dmw.kernel.config import SelfRegistration, SignUpApproval
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId

if TYPE_CHECKING:
    from dmw.accounts.domain.credentials import (
        Password,
        PasswordHash,
        PasswordPolicy,
        SecretToken,
    )
    from dmw.accounts.domain.users import MessageLocale
    from dmw.accounts.domain.values import DisplayName, EmailAddress
    from dmw.accounts.email.outbox import EmailOutbox
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.ports import Clock, PasswordHasher
    from dmw.accounts.services.account_capacity import AccountCapacity, RegistrationClosure
    from dmw.accounts.services.email_links import EmailTokenIssuer
    from dmw.accounts.services.onboarding import AccountOnboarding
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.request_throttle import ClientAddress, RequestThrottle
    from dmw.kernel.config import SignUpSettings

_PROOF_ATTEMPTS: Final = 3
"""Conditional proof writes before `EMAIL_LINK_CONFLICT`; each miss needs another change."""


@dataclass(frozen=True, slots=True, kw_only=True)
class RegistrationStatus:
    """What the sign-in page offers."""

    self_registration: SelfRegistration
    email_delivery: bool
    """False with sender `none`: no email is delivered; verification needs mail configured."""
    closed_because: RegistrationClosure | None
    """Why a mode other than `off` takes no one now (`AccountCapacity`)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Registration:
    email: EmailAddress
    password: Password
    display_name: DisplayName
    locale: MessageLocale


@final
class RegistrationService:
    __slots__ = (
        "_capacity",
        "_clock",
        "_hasher",
        "_history",
        "_issuer",
        "_mode",
        "_onboarding",
        "_outbox",
        "_policy",
        "_settings",
        "_throttle",
        "_users",
    )

    def __init__(  # noqa: PLR0913 - collaborators are injected by keyword
        self,
        *,
        users: UserRecords,
        hasher: PasswordHasher,
        policy: PasswordPolicy,
        clock: Clock,
        issuer: EmailTokenIssuer,
        outbox: EmailOutbox,
        throttle: RequestThrottle,
        mode: SelfRegistration,
        settings: SignUpSettings,
        history: PermissionHistoryService,
        onboarding: AccountOnboarding,
        capacity: AccountCapacity,
    ) -> None:
        self._capacity = capacity
        self._onboarding = onboarding
        self._users = users
        self._hasher = hasher
        self._policy = policy
        self._clock = clock
        self._issuer = issuer
        self._outbox = outbox
        self._throttle = throttle
        self._mode = mode
        self._settings = settings
        self._history = history

    def _shown_mode(self) -> SelfRegistration:
        """The configured mode, read as the sign-in page reads it."""
        return (
            self._mode
            if self._mode is SelfRegistration.OFF
            else SelfRegistration.WITH_APPROVAL
            if self._settings.approval is SignUpApproval.REQUIRED
            else SelfRegistration.OPEN
        )

    @property
    def email_delivery(self) -> bool:
        return self._outbox.delivers

    async def status(self) -> RegistrationStatus:
        mode = self._shown_mode()
        return RegistrationStatus(
            self_registration=mode,
            email_delivery=self.email_delivery,
            closed_because=None
            if mode is SelfRegistration.OFF
            else (await self._capacity.read()).registration_closure,
        )

    async def register(self, registration: Registration, address: ClientAddress) -> None:
        """Create a `pending_verification` account and mail its link. Answers the same
        whether or not the email has an account."""
        if self._mode is SelfRegistration.OFF:
            raise DmwError(
                ErrorCode.SELF_REGISTRATION_CLOSED,
                "This installation creates accounts by invitation only.",
            )
        self._throttle.admit(registration.email, address)
        self._policy.check(registration.password)
        password_hash = await self._hasher.hash(registration.password)
        # Before the lookup, so a known and an unknown email get the same answer.
        await self._capacity.require_new_account(None)
        user = User(
            id=UserId.generate(),
            email=registration.email,
            display_name=registration.display_name,
            account_role=AccountRole.MEMBER,
            state=AccountState.PENDING_VERIFICATION,
            created_at=self._clock.now(),
            locale=registration.locale,
        )
        outcome = await self._users.insert(user, password_hash, first_administrator=False)
        if outcome is AccountInsert.INSERTED:
            await self.account_registered(user)
            return
        existing = await self._users.find_by_email(registration.email)
        if existing is not None:
            await self._answer_existing(existing)

    async def account_registered(self, user: User) -> None:
        """Also used after the invitee submits their own password and display name."""
        await self._history.account_changed(user, None, actor=user.id)
        await self._send_verification(user)
        if self._settings.notify_administrators and await self._onboarding.needs_approval(user):
            for administrator in await self._users.list_all():
                if (
                    administrator.account_role is AccountRole.ADMINISTRATOR
                    and administrator.state is AccountState.ACTIVE
                    and administrator.notify_sign_ups
                ):
                    self._outbox.submit(
                        OutgoingEmail(
                            recipient=administrator.email,
                            recipient_name=administrator.display_name.text,
                            locale=administrator.locale,
                            template=EmailTemplate.SIGN_UP_REVIEW,
                            link=self._issuer.links.page("/administration/accounts"),
                            person_name=user.display_name.text,
                            person_email=user.email.normalised,
                        )
                    )

    async def request_verification(self, email: EmailAddress, address: ClientAddress) -> None:
        """Send a new verification link if the email has an unverified account."""
        self._throttle.admit(email, address)
        user = await self._users.find_by_email(email)
        if user is not None and user.state is AccountState.PENDING_VERIFICATION:
            await self._send_verification(user)

    async def confirm_verification(self, token: SecretToken) -> User:
        """Use a verification link once; the account moves on (or stays, if it already
        has). `EMAIL_LINK_INVALID` for any link that does not work. The link is used only
        once the proof is written, so after `EMAIL_LINK_CONFLICT` it can be tried again."""
        link = await self._issuer.check(token, EmailTokenPurpose.VERIFY_EMAIL)
        verified = await self.prove_email(link.user_id, generation=link.credential_generation)
        await self._issuer.finish(link)
        return verified

    async def prove_email(
        self,
        user_id: UserId,
        *,
        generation: int,
        password_hash: PasswordHash | None = None,
    ) -> User:
        """The email's owner proved it with a link issued at credential `generation`. One
        conditional write requires that generation, records the proof and moves the
        account on; a reset's `password_hash` is set in the same write.
        `EMAIL_LINK_INVALID` once a credential was set after the link: the proof never
        passes to it. `EMAIL_LINK_CONFLICT` if other changes to the account came first on
        every attempt."""
        for _ in range(_PROOF_ATTEMPTS):
            user = await existing_user(self._users, user_id)
            if user.credential_generation != generation or not user.may_hold_credential:
                raise email_link_invalid()
            event = (
                None
                if user.state is not AccountState.PENDING_VERIFICATION
                else AccountEvent.VERIFY_EMAIL
                if await self._onboarding.needs_approval(user)
                else AccountEvent.VERIFY_EMAIL_OPEN
            )
            target = user.state if event is None else ACCOUNT_STATE_MACHINE.apply(user.state, event)
            if event is not None and target in COUNTED_ACCOUNT_STATES:
                # Proven, the account starts to count; the link stays usable to try later.
                await self._capacity.require_account_slot()
            if event is not None and target is AccountState.ACTIVE:
                await self._onboarding.join_groups(user, actor=user.id)
            proven = await self._users.mark_email_verified(
                user, target=target, generation=generation, password_hash=password_hash
            )
            if proven is None:
                continue  # The state or the generation changed meanwhile: read it again.
            if event is not None:
                await self._history.account_changed(proven, user.state, actor=user.id)
                if proven.state is AccountState.PENDING_APPROVAL:
                    self._mail(proven, EmailTemplate.AWAITING_APPROVAL, APP_START_PAGE)
            return proven
        raise DmwError(
            ErrorCode.EMAIL_LINK_CONFLICT,
            "The account changed while this link was used. Try the link again.",
        )

    async def send_password_reset(self, user: User) -> None:
        """Mail a reset link; confirming it proves the email before it sets a password.
        Nothing for an account that may hold no credential."""
        if not user.may_hold_credential:
            return
        link = await self._issuer.issue_link(user, EmailTokenPurpose.RESET_PASSWORD)
        self._outbox.submit(account_email(user, EmailTemplate.PASSWORD_RESET, link))

    async def _answer_existing(self, user: User) -> None:
        if user.invited:
            # A seed's passwordless placeholder is never claimed by a sign-up: its owner
            # proves the email with a reset link first, which then sets the password.
            if user.state in RESETTABLE_STATES:
                await self.send_password_reset(user)
        elif user.state is AccountState.PENDING_VERIFICATION:
            await self._send_verification(user)
        elif (
            user.state in {AccountState.ACTIVE, AccountState.PENDING_APPROVAL}
            and user.may_hold_credential
        ):
            self._mail(user, EmailTemplate.ACCOUNT_EXISTS, SIGN_IN_PAGE)
        # Any other account gets nothing; the answer is the same anyway.

    async def _send_verification(self, user: User) -> None:
        link = await self._issuer.issue_link(user, EmailTokenPurpose.VERIFY_EMAIL)
        self._outbox.submit(account_email(user, EmailTemplate.EMAIL_VERIFICATION, link))

    def _mail(self, user: User, template: EmailTemplate, page: str) -> None:
        self._outbox.submit(account_email(user, template, self._issuer.links.page(page)))


def account_email(user: User, template: EmailTemplate, link: str) -> OutgoingEmail:
    """A mail to `user`, in their language."""
    return OutgoingEmail(
        recipient=user.email,
        recipient_name=user.display_name.text,
        locale=user.locale,
        template=template,
        link=link,
    )
