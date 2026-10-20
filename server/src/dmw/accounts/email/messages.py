"""What accounts sends by email, before and after rendering. No transport here."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dmw.accounts.domain.users import MessageLocale
    from dmw.accounts.domain.values import EmailAddress


class EmailTemplate(StrEnum):
    EMAIL_VERIFICATION = "email_verification"
    """After registering: the link that proves the address."""
    PASSWORD_RESET = "password_reset"  # noqa: S105 - a template name, not a password
    ACCOUNT_EXISTS = "account_exists"
    """Someone registered with an address that has an account: say so to its owner only,
    so the registration answer reveals nothing (no account enumeration)."""
    AWAITING_APPROVAL = "awaiting_approval"
    """The address is verified; an administrator decides next."""
    ACCOUNT_APPROVED = "account_approved"
    ACCOUNT_REJECTED = "account_rejected"
    SIGN_UP_REVIEW = "sign_up_review"


@dataclass(frozen=True, slots=True, kw_only=True)
class OutgoingEmail:
    """One mail to one person, in their language."""

    recipient: EmailAddress
    recipient_name: str
    locale: MessageLocale
    template: EmailTemplate
    person_name: str = ""
    person_email: str = ""
    link: str = field(repr=False)
    """The one link of the mail. It may carry a one-time token, so it is never logged."""


@dataclass(frozen=True, slots=True, kw_only=True)
class RenderedEmail:
    """A mail as a sender transmits it."""

    template: EmailTemplate
    to: str
    subject: str
    text: str = field(repr=False)
    html: str = field(repr=False)
    link: str = field(repr=False)
