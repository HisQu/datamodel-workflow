"""The texts of accounts' mails, in English and German, and rendering them (pure).

Reworded from v1's `auth.verify_email.*` and `auth.password_reset.*` texts. The signature
is the configured installation name, not a team named in the text.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.users import MessageLocale
from dmw.accounts.email.messages import EmailTemplate, RenderedEmail

if TYPE_CHECKING:
    from dmw.accounts.email.messages import OutgoingEmail


@dataclass(frozen=True, slots=True, kw_only=True)
class _Texts:
    subject: str
    body: tuple[str, ...]
    """Paragraphs before the link."""
    action: str
    """The text of the link."""
    after: tuple[str, ...]
    """Paragraphs after the link."""


@dataclass(frozen=True, slots=True, kw_only=True)
class _Frame:
    greeting: str
    """`{name}` is the recipient's display name."""
    closing: str
    """`{installation}` is the configured installation name."""


_FRAMES: Final = {
    MessageLocale.ENGLISH: _Frame(greeting="Hello {name},", closing="{installation}"),
    MessageLocale.GERMAN: _Frame(greeting="Hallo {name},", closing="{installation}"),
}

_TEXTS: Final[dict[MessageLocale, dict[EmailTemplate, _Texts]]] = {
    MessageLocale.ENGLISH: {
        EmailTemplate.EMAIL_VERIFICATION: _Texts(
            subject="Confirm your email address",
            body=("Please confirm that this email address is yours.",),
            action="Confirm email address",
            after=(
                "The link works once, for {minutes} minutes.",
                "If you did not create an account, ignore this email.",
            ),
        ),
        EmailTemplate.PASSWORD_RESET: _Texts(
            subject="Reset your password",
            body=("Someone asked to reset the password of your account.",),
            action="Choose a new password",
            after=(
                "The link works once, for {minutes} minutes. Choosing a new password signs "
                "you out everywhere.",
                "If you did not ask for this, ignore this email. Your password stays as it is.",
            ),
        ),
        EmailTemplate.ACCOUNT_EXISTS: _Texts(
            subject="You already have an account",
            body=(
                "Someone tried to create an account with this email address, but it has one "
                "already.",
            ),
            action="Sign in",
            after=(
                'If you forgot your password, choose "Forgot password" on the sign-in page.',
                "If this was not you, ignore this email.",
            ),
        ),
        EmailTemplate.AWAITING_APPROVAL: _Texts(
            subject="Your email address is confirmed",
            body=(
                "Thank you. An administrator now checks your registration. We write to you "
                "again when your account is ready.",
            ),
            action="Open DMW",
            after=(),
        ),
        EmailTemplate.ACCOUNT_REJECTED: _Texts(
            subject="Your registration was declined",
            body=("An administrator rejected your account registration.",),
            action="Open DMW",
            after=(),
        ),
        EmailTemplate.SIGN_UP_REVIEW: _Texts(
            subject="New account registration",
            body=("A person signed up: {person_name} ({person_email}).",),
            action="Review pending accounts",
            after=(),
        ),
        EmailTemplate.ACCOUNT_APPROVED: _Texts(
            subject="Your account is ready",
            body=("An administrator approved your account. You can sign in now.",),
            action="Sign in",
            after=(),
        ),
    },
    MessageLocale.GERMAN: {
        EmailTemplate.EMAIL_VERIFICATION: _Texts(
            subject="Bestätigen Sie Ihre E-Mail-Adresse",
            body=("Bitte bestätigen Sie, dass diese E-Mail-Adresse Ihnen gehört.",),
            action="E-Mail-Adresse bestätigen",
            after=(
                "Der Link funktioniert einmal, {minutes} Minuten lang.",
                "Wenn Sie kein Konto angelegt haben, ignorieren Sie diese E-Mail.",
            ),
        ),
        EmailTemplate.PASSWORD_RESET: _Texts(
            subject="Passwort zurücksetzen",
            body=("Jemand hat verlangt, das Passwort Ihres Kontos zurückzusetzen.",),
            action="Neues Passwort wählen",
            after=(
                "Der Link funktioniert einmal, {minutes} Minuten lang. Mit dem neuen Passwort "
                "werden Sie überall abgemeldet.",
                "Wenn Sie das nicht verlangt haben, ignorieren Sie diese E-Mail. Ihr Passwort "
                "bleibt, wie es ist.",
            ),
        ),
        EmailTemplate.ACCOUNT_EXISTS: _Texts(
            subject="Sie haben bereits ein Konto",
            body=(
                "Jemand wollte mit dieser E-Mail-Adresse ein Konto anlegen, aber es gibt schon "
                "eines.",
            ),
            action="Anmelden",
            after=(
                "Wenn Sie Ihr Passwort vergessen haben, wählen Sie auf der Anmeldeseite "
                "„Passwort vergessen“.",
                "Wenn Sie das nicht waren, ignorieren Sie diese E-Mail.",
            ),
        ),
        EmailTemplate.AWAITING_APPROVAL: _Texts(
            subject="Ihre E-Mail-Adresse ist bestätigt",
            body=(
                "Danke. Eine Administratorin oder ein Administrator prüft nun Ihre "
                "Registrierung. Wir schreiben Ihnen wieder, sobald Ihr Konto bereit ist.",
            ),
            action="DMW öffnen",
            after=(),
        ),
        EmailTemplate.ACCOUNT_REJECTED: _Texts(
            subject="Ihre Registrierung wurde abgelehnt",
            body=("Eine Administratorin oder ein Administrator hat Ihre Registrierung abgelehnt.",),
            action="DMW öffnen",
            after=(),
        ),
        EmailTemplate.SIGN_UP_REVIEW: _Texts(
            subject="Neue Kontoregistrierung",
            body=("Eine Person hat sich registriert: {person_name} ({person_email}).",),
            action="Ausstehende Konten prüfen",
            after=(),
        ),
        EmailTemplate.ACCOUNT_APPROVED: _Texts(
            subject="Ihr Konto ist bereit",
            body=("Ihr Konto wurde freigegeben. Sie können sich jetzt anmelden.",),
            action="Anmelden",
            after=(),
        ),
    },
}


def render_email(
    email: OutgoingEmail, *, installation_name: str, link_lifetime_minutes: int
) -> RenderedEmail:
    """The mail's subject, plain text and HTML. Every inserted value is escaped in HTML."""
    texts = _TEXTS[email.locale][email.template]
    frame = _FRAMES[email.locale]
    greeting = frame.greeting.format(name=email.recipient_name)
    body = [
        paragraph.format(person_name=email.person_name, person_email=email.person_email)
        for paragraph in texts.body
    ]
    after = [paragraph.format(minutes=link_lifetime_minutes) for paragraph in texts.after]
    closing = frame.closing.format(installation=installation_name)
    subject = f"{texts.subject} · {installation_name}"
    text = "\n\n".join([greeting, *body, f"{texts.action}: {email.link}", *after, closing])
    paragraphs = "".join(f"<p>{html.escape(paragraph)}</p>" for paragraph in [greeting, *body])
    closing_paragraphs = "".join(f"<p>{html.escape(paragraph)}</p>" for paragraph in after)
    link = html.escape(email.link, quote=True)
    markup = (
        f'{paragraphs}<p><a href="{link}">{html.escape(texts.action)}</a></p>'
        f"{closing_paragraphs}<p>{html.escape(closing)}</p>"
    )
    return RenderedEmail(
        template=email.template,
        to=email.recipient.normalised,
        subject=subject,
        text=text,
        html=markup,
        link=email.link,
    )
