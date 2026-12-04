"""`EmailSender` adapter `resend`: Resend's HTTP API, `POST /emails` (as v1, via its API
instead of its SDK, so no extra dependency).

The API key goes only into the request header: never into a record, a problem or a log
line. The request goes through the kernel's outward HTTP client.
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.provider_http import NoAnswer, OutwardRequest, ProviderHttp

if TYPE_CHECKING:
    from dmw.accounts.email.messages import RenderedEmail
    from dmw.kernel.config import EmailSettings

_ACCEPTED_STATUSES: Final = frozenset({200, 201, 202})
_ERROR_BODY_LIMIT: Final = 4096
_PROVIDER_MESSAGE_LIMIT: Final = 200
_LINK: Final = re.compile(r"\b(?:https?|ftp)://\S+|\bwww\.\S+", re.IGNORECASE)
"""A link Resend may echo from the email it refused: a sign-in link carries its token."""
_TOKEN: Final = re.compile(r"\bdmw[a-z]_[A-Za-z0-9_-]+|(?<=[?&]token=)[^\s&]+")
"""A token Resend may echo without the link around it: a page's path and query alone, or the
token itself (every family Accounts issues, `TokenPurpose`)."""


@final
class ResendEmailSender:
    __slots__ = ("_http", "_settings")

    def __init__(self, settings: EmailSettings) -> None:
        self._settings = settings
        self._http = ProviderHttp(
            provider="The mail service", timeout_seconds=settings.request_timeout_seconds
        )

    @property
    def delivers(self) -> bool:
        return True

    async def send(self, email: RenderedEmail) -> None:
        answer = await self._http.exchange(_resend_request(self._settings, email))
        if isinstance(answer, NoAnswer):
            raise _failed(status=None, reason=answer.error)
        if answer.status not in _ACCEPTED_STATUSES:
            raise _failed(
                status=answer.status,
                reason="refused",
                provider_message=self._provider_message(answer.body),
            )

    def _provider_message(self, body: bytes) -> str:
        """What Resend says about a refusal ("The domain is not verified"), short, without
        the key and without links, for the operator who has to fix it."""
        try:
            message = json.loads(body[:_ERROR_BODY_LIMIT])["message"]
        except (ValueError, KeyError, TypeError):
            return ""
        if not isinstance(message, str):
            return ""
        key = self._settings.resend_api_key.get_secret_value()
        printable = "".join(character for character in message if character.isprintable())
        unlinked = _LINK.sub("[link]", printable.replace(key, "[key]"))
        return _TOKEN.sub("[token]", unlinked)[:_PROVIDER_MESSAGE_LIMIT]


def _resend_request(settings: EmailSettings, email: RenderedEmail) -> OutwardRequest:
    body = {
        "from": settings.from_address,
        "to": [email.to],
        "subject": email.subject,
        "text": email.text,
        "html": email.html,
    }
    return OutwardRequest(
        "POST",
        f"{settings.resend_api_url.rstrip('/')}/emails",
        {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.resend_api_key.get_secret_value()}",
        },
        compact_json_text(body).encode("utf-8"),
    )


def _failed(*, status: int | None, reason: str, provider_message: str = "") -> DmwError:
    explanation = f"HTTP {status}: {provider_message}" if provider_message else f"HTTP {status}"
    return DmwError(
        ErrorCode.DEPENDENCY_UNAVAILABLE,
        "The mail service did not take the email"
        + (f" ({explanation})." if status is not None else f" ({reason})."),
        details={"dependency": "resend", "status": status, "reason": reason},
    )
