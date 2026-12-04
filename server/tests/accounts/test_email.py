"""Mail of accounts without MongoDB: the texts, the background outbox, and the `resend`
adapter against a local stand-in for Resend's API. Addresses and keys are fictional."""

from __future__ import annotations

import json
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import TYPE_CHECKING, Final, override

import pytest
from pydantic import SecretStr

from dmw.accounts import EmailAddress, EmailTemplate, MessageLocale, RecordingEmailSender
from dmw.accounts.adapters.resend_email_sender import ResendEmailSender
from dmw.accounts.email.messages import OutgoingEmail
from dmw.accounts.email.outbox import EmailOutbox
from dmw.accounts.email.templates import render_email
from dmw.kernel.config import EmailSenderKind, EmailSettings
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.accounts import RenderedEmail

FICTIONAL_KEY: Final = "re_fictional_test_key_0123456789"
LINK: Final = "https://dmw.example.invalid/verify?token=dmwv_fictional"


def _outgoing(locale: MessageLocale = MessageLocale.ENGLISH) -> OutgoingEmail:
    return OutgoingEmail(
        recipient=EmailAddress("kim.mail@example.org"),
        recipient_name="Kim <Mail>",
        locale=locale,
        template=EmailTemplate.EMAIL_VERIFICATION,
        link=LINK,
    )


class _ResendStandIn(HTTPServer):
    def __init__(self, status: HTTPStatus) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.status = status
        self.answer = b'{"id":"fictional-email-id"}'
        self.requests: list[tuple[str, str | None, dict[str, object]]] = []


class _Handler(BaseHTTPRequestHandler):
    server: _ResendStandIn

    @override
    def log_message(self, format: str, *args: object) -> None:
        return

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        self.server.requests.append((self.path, self.headers.get("Authorization"), body))
        answer = self.server.answer
        self.send_response(self.server.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)


@pytest.fixture
def resend_stand_in(request: pytest.FixtureRequest) -> Iterator[_ResendStandIn]:
    status = getattr(request, "param", HTTPStatus.OK)
    server = _ResendStandIn(status)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def _resend(server: _ResendStandIn) -> ResendEmailSender:
    return ResendEmailSender(
        EmailSettings(
            sender=EmailSenderKind.RESEND,
            from_address="DMW <dmw@example.invalid>",
            installation_name="DMW Test",
            resend_api_key=SecretStr(FICTIONAL_KEY),
            resend_api_url=f"http://127.0.0.1:{server.server_port}",
            request_timeout_seconds=5,
        )
    )


def _rendered(locale: MessageLocale = MessageLocale.ENGLISH) -> RenderedEmail:
    return render_email(_outgoing(locale), installation_name="DMW Test", link_lifetime_minutes=30)


def test_texts_name_the_installation_and_escape_inserted_values() -> None:
    english = _rendered()
    assert english.subject == "Confirm your email address · DMW Test"
    assert "30 minutes" in english.text
    assert LINK in english.text
    assert "Kim &lt;Mail&gt;" in english.html
    assert "<Mail>" not in english.html
    german = _rendered(MessageLocale.GERMAN)
    assert german.subject.startswith("Bestätigen Sie Ihre E-Mail-Adresse")
    assert "30 Minuten" in german.text


@pytest.mark.parametrize("template", list(EmailTemplate))
@pytest.mark.parametrize("locale", list(MessageLocale))
def test_every_template_has_texts_in_every_language(
    template: EmailTemplate, locale: MessageLocale
) -> None:
    outgoing = OutgoingEmail(
        recipient=EmailAddress("lu.lang@example.org"),
        recipient_name="Lu",
        locale=locale,
        template=template,
        link="https://dmw.example.invalid/login",
    )
    rendered = render_email(outgoing, installation_name="DMW Test", link_lifetime_minutes=30)
    assert rendered.subject
    assert 'href="https://dmw.example.invalid/login"' in rendered.html


@pytest.mark.asyncio
async def test_resend_adapter_posts_one_email_with_the_key_in_the_header_only(
    resend_stand_in: _ResendStandIn,
) -> None:
    await _resend(resend_stand_in).send(_rendered())

    [(path, authorization, body)] = resend_stand_in.requests
    assert path == "/emails"
    assert authorization == f"Bearer {FICTIONAL_KEY}"
    assert body["from"] == "DMW <dmw@example.invalid>"
    assert body["to"] == ["kim.mail@example.org"]
    assert body["subject"] == "Confirm your email address · DMW Test"
    assert FICTIONAL_KEY not in compact_json_text(body)


@pytest.mark.asyncio
@pytest.mark.parametrize("resend_stand_in", [HTTPStatus.UNPROCESSABLE_ENTITY], indirect=True)
async def test_resend_refusal_is_dependency_unavailable_without_the_key(
    resend_stand_in: _ResendStandIn,
) -> None:
    with pytest.raises(DmwError) as raised:
        await _resend(resend_stand_in).send(_rendered())
    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert raised.value.details["status"] == HTTPStatus.UNPROCESSABLE_ENTITY
    assert FICTIONAL_KEY not in str(raised.value)
    assert FICTIONAL_KEY not in compact_json_text(dict(raised.value.details))


@pytest.mark.asyncio
@pytest.mark.parametrize("resend_stand_in", [HTTPStatus.FORBIDDEN], indirect=True)
async def test_resend_refusal_names_what_resend_says_but_never_the_key(
    resend_stand_in: _ResendStandIn,
) -> None:
    resend_stand_in.answer = compact_json_text(
        {"statusCode": 403, "message": f"The domain is not verified ({FICTIONAL_KEY})"}
    ).encode()
    with pytest.raises(DmwError) as raised:
        await _resend(resend_stand_in).send(_rendered())
    assert "HTTP 403: The domain is not verified" in raised.value.message
    assert FICTIONAL_KEY not in raised.value.message
    assert FICTIONAL_KEY not in compact_json_text(dict(raised.value.details))


@pytest.mark.asyncio
@pytest.mark.parametrize("resend_stand_in", [HTTPStatus.UNPROCESSABLE_ENTITY], indirect=True)
async def test_resend_refusal_never_repeats_a_link_from_the_email(
    resend_stand_in: _ResendStandIn,
) -> None:
    """A sign-in link carries its token, and the refusal's words reach logs and problems."""
    link = "https://dmw.example.org/sign-in?token=fictional-sign-in-token"
    resend_stand_in.answer = compact_json_text(
        {"statusCode": 422, "message": f"Invalid html near {link} in the body"}
    ).encode()
    with pytest.raises(DmwError) as raised:
        await _resend(resend_stand_in).send(_rendered())
    assert "HTTP 422: Invalid html near [link] in the body" in raised.value.message
    assert "fictional-sign-in-token" not in raised.value.message


@pytest.mark.asyncio
@pytest.mark.parametrize("resend_stand_in", [HTTPStatus.UNPROCESSABLE_ENTITY], indirect=True)
@pytest.mark.parametrize(
    ("echo", "token"),
    [
        ("/reset-password?token=fictional-reset-token&lang=en", "fictional-reset-token"),
        ("dmwr_F1ct10nalResetTokenF1ct10nal", "F1ct10nalResetTokenF1ct10nal"),
    ],
)
async def test_resend_refusal_never_repeats_a_token_from_the_email(
    resend_stand_in: _ResendStandIn, echo: str, token: str
) -> None:
    """A refusal may quote the link's path and query alone, or the token alone."""
    resend_stand_in.answer = compact_json_text(
        {"statusCode": 422, "message": f"Invalid html near {echo} in the body"}
    ).encode()
    with pytest.raises(DmwError) as raised:
        await _resend(resend_stand_in).send(_rendered())
    assert "HTTP 422: Invalid html near " in raised.value.message
    assert token not in raised.value.message


class _FailingSender:
    @property
    def delivers(self) -> bool:
        return True

    async def send(self, email: RenderedEmail) -> None:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, f"refused {email.template}")


@pytest.mark.asyncio
async def test_the_outbox_sends_in_the_background_and_swallows_failures() -> None:
    recording = RecordingEmailSender()
    outbox = EmailOutbox(recording, installation_name="DMW Test", link_lifetime_minutes=30)
    outbox.submit(_outgoing())
    await outbox.wait_until_sent()
    assert [mail.link for mail in recording.recorded] == [LINK]
    assert not outbox.delivers

    failing = EmailOutbox(_FailingSender(), installation_name="DMW Test", link_lifetime_minutes=30)
    failing.submit(_outgoing())
    await failing.wait_until_sent()
