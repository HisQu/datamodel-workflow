"""What the accounts module sends outward, through the kernel's outward HTTP client
(consolidation X-H1), from each adapter's real entry point: Hydra's administration API
(ADR-0024) and Resend's `POST /emails`, with their time limits and the error each outcome
becomes. Recorded at `ProviderHttp.exchange`; nothing is sent. All values are fictional."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import SecretStr

from dmw.accounts import EmailTemplate
from dmw.accounts.adapters.hydra_engine import HydraEngine
from dmw.accounts.adapters.resend_email_sender import ResendEmailSender
from dmw.accounts.email.messages import RenderedEmail
from dmw.kernel.config import EmailSenderKind, EmailSettings
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.provider_http import NoAnswer, ProviderResponse

if TYPE_CHECKING:
    from tests.outward_http import OutwardHttpRecorder

pytestmark = pytest.mark.asyncio

ADMIN: Final = "http://127.0.0.1:4445"
FICTIONAL_KEY: Final = "re_fictional_test_key_0123456789"
JSON_HEADERS: Final = {"Content-Type": "application/json", "Accept": "application/json"}
STALLED: Final = NoAnswer("TimeoutError", timed_out=True)


async def test_hydra_reads_a_login_challenge_with_a_get_within_ten_seconds(
    outward_http: OutwardHttpRecorder,
) -> None:
    # Spec: Hydra's admin API v2, GET /admin/oauth2/auth/requests/login?login_challenge=…
    outward_http.answers.append(
        ProviderResponse(200, b'{"client": {"client_id": "app"}, "requested_scope": ["openid"]}')
    )

    login = await HydraEngine(ADMIN + "/").login_request("c 1&2")

    [sent] = outward_http.sent
    assert (sent.timeout_seconds, sent.request.method, sent.request.body) == (10, "GET", None)
    assert sent.request.url == f"{ADMIN}/admin/oauth2/auth/requests/login?login_challenge=c+1%262"
    assert sent.request.headers == JSON_HEADERS
    assert (login.client_id, login.requested_scopes) == ("app", ("openid",))


async def test_hydra_accepts_a_login_with_a_put_of_compact_json(
    outward_http: OutwardHttpRecorder,
) -> None:
    # Spec: accept login is PUT …/requests/login/accept with {"subject", "remember": false};
    # Hydra's answer names where the browser goes next.
    outward_http.answers.append(ProviderResponse(200, b'{"redirect_to": "https://next.invalid"}'))

    target = await HydraEngine(ADMIN).accept_login("c1", subject="pseudonym-1")

    [sent] = outward_http.sent
    assert (sent.request.method, sent.request.url) == (
        "PUT",
        f"{ADMIN}/admin/oauth2/auth/requests/login/accept?login_challenge=c1",
    )
    assert sent.request.body == b'{"subject":"pseudonym-1","remember":false}'
    assert target == "https://next.invalid"


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        # An unknown challenge stays "unknown" even when its refusal's body stalls.
        (ProviderResponse(404, b"", STALLED), ErrorCode.RESOURCE_NOT_FOUND),
        (ProviderResponse(410, b"gone"), ErrorCode.RESOURCE_NOT_FOUND),
        (ProviderResponse(500, b"{}"), ErrorCode.DEPENDENCY_UNAVAILABLE),
        (ProviderResponse(200, b"", STALLED), ErrorCode.DEPENDENCY_UNAVAILABLE),
        (ProviderResponse(200, b"not json"), ErrorCode.DEPENDENCY_UNAVAILABLE),
        (NoAnswer("URLError", timed_out=False), ErrorCode.DEPENDENCY_UNAVAILABLE),
    ],
)
async def test_hydra_outcomes_keep_their_error_classes(
    outward_http: OutwardHttpRecorder, answer: ProviderResponse | NoAnswer, code: ErrorCode
) -> None:
    outward_http.answers.append(answer)

    with pytest.raises(DmwError) as raised:
        await HydraEngine(ADMIN).consent_request("c1")

    assert raised.value.code is code


def _resend() -> ResendEmailSender:
    return ResendEmailSender(
        EmailSettings(
            sender=EmailSenderKind.RESEND,
            from_address="DMW <dmw@example.invalid>",
            installation_name="DMW Test",
            resend_api_key=SecretStr(FICTIONAL_KEY),
            resend_api_url="https://api.resend.example.invalid/",
            request_timeout_seconds=5,
        )
    )


def _email() -> RenderedEmail:
    return RenderedEmail(
        template=EmailTemplate.EMAIL_VERIFICATION,
        to="kim@example.org",
        subject="Hello",
        text="Hi",
        html="<p>Hi</p>",
        link="https://dmw.example.invalid/verify?token=dmwv_fictional",
    )


async def test_resend_posts_the_email_with_the_key_only_in_the_authorization_header(
    outward_http: OutwardHttpRecorder,
) -> None:
    # Spec: Resend's POST /emails within the configured time; the key goes only into the
    # request header, never into the body or a printed request.
    outward_http.answers.append(ProviderResponse(202, b"", STALLED))  # accepted is accepted

    await _resend().send(_email())

    [sent] = outward_http.sent
    assert (sent.timeout_seconds, sent.request.method) == (5, "POST")
    assert sent.request.url == "https://api.resend.example.invalid/emails"
    assert sent.request.headers == {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {FICTIONAL_KEY}",
    }
    assert sent.request.body is not None
    assert json.loads(sent.request.body) == {
        "from": "DMW <dmw@example.invalid>",
        "to": ["kim@example.org"],
        "subject": "Hello",
        "text": "Hi",
        "html": "<p>Hi</p>",
    }
    assert FICTIONAL_KEY not in repr(sent.request)


@pytest.mark.parametrize(
    ("answer", "status", "reason"),
    [
        (NoAnswer("URLError", timed_out=False), None, "URLError"),
        (ProviderResponse(403, b"", STALLED), 403, "refused"),  # the refusal stays a refusal
        (ProviderResponse(301, b""), 301, "refused"),
    ],
)
async def test_resend_outcomes_are_dependency_unavailable_with_their_status(
    outward_http: OutwardHttpRecorder,
    answer: ProviderResponse | NoAnswer,
    status: int | None,
    reason: str,
) -> None:
    outward_http.answers.append(answer)

    with pytest.raises(DmwError) as raised:
        await _resend().send(_email())

    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert raised.value.details == {"dependency": "resend", "status": status, "reason": reason}
