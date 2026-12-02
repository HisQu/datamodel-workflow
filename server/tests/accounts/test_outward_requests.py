"""The requests the accounts module sends outward, as each adapter builds them for the kernel's
outward HTTP client (consolidation X-H1): Hydra's administration API (ADR-0024) and Resend's
`POST /emails`. Pure: nothing is sent. Addresses, challenges and keys are fictional."""

from __future__ import annotations

import json
from typing import Final

from pydantic import SecretStr

from dmw.accounts import EmailTemplate
from dmw.accounts.adapters.hydra_engine import hydra_request
from dmw.accounts.adapters.resend_email_sender import resend_request
from dmw.accounts.email.messages import RenderedEmail
from dmw.kernel.config import EmailSenderKind, EmailSettings

ADMIN: Final = "http://127.0.0.1:4445"
FICTIONAL_KEY: Final = "re_fictional_test_key_0123456789"


def test_hydra_reads_a_challenge_with_a_get_and_no_body() -> None:
    # Spec: Hydra's admin API v2, GET /admin/oauth2/auth/requests/login?login_challenge=…
    request = hydra_request(ADMIN, "GET", "/requests/login", {"login_challenge": "c 1&2"}, None)

    assert (request.method, request.url, request.body) == (
        "GET",
        f"{ADMIN}/admin/oauth2/auth/requests/login?login_challenge=c+1%262",
        None,
    )
    assert request.headers == {"Content-Type": "application/json", "Accept": "application/json"}


def test_hydra_answers_a_challenge_with_a_put_of_compact_json() -> None:
    # Spec: accept login is PUT …/requests/login/accept with {"subject", "remember": false}.
    request = hydra_request(
        ADMIN,
        "PUT",
        "/requests/login/accept",
        {"login_challenge": "c1"},
        {"subject": "pseudonym-1", "remember": False},
    )

    assert (request.method, request.url) == (
        "PUT",
        f"{ADMIN}/admin/oauth2/auth/requests/login/accept?login_challenge=c1",
    )
    assert request.body == b'{"subject":"pseudonym-1","remember":false}'


def test_resend_posts_the_email_with_the_key_only_in_the_authorization_header() -> None:
    # Spec: Resend's POST /emails; the key goes only into the request header (no record, no
    # body, no log line).
    settings = EmailSettings(
        sender=EmailSenderKind.RESEND,
        from_address="DMW <dmw@example.invalid>",
        installation_name="DMW Test",
        resend_api_key=SecretStr(FICTIONAL_KEY),
        resend_api_url="https://api.resend.example.invalid/",
        request_timeout_seconds=5,
    )
    email = RenderedEmail(
        template=EmailTemplate.EMAIL_VERIFICATION,
        to="kim@example.org",
        subject="Hello",
        text="Hi",
        html="<p>Hi</p>",
        link="https://dmw.example.invalid/verify?token=dmwv_fictional",
    )

    request = resend_request(settings, email)

    assert (request.method, request.url) == ("POST", "https://api.resend.example.invalid/emails")
    assert request.headers == {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {FICTIONAL_KEY}",
    }
    assert request.body is not None
    assert FICTIONAL_KEY.encode() not in request.body
    assert json.loads(request.body) == {
        "from": "DMW <dmw@example.invalid>",
        "to": ["kim@example.org"],
        "subject": "Hello",
        "text": "Hi",
        "html": "<p>Hi</p>",
    }
