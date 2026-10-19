"""`EmailSender` adapter `resend`: Resend's HTTP API, `POST /emails` (as v1, via its API
instead of its SDK, so no extra dependency).

The API key goes only into the request header: never into a record, a problem or a log
line. The request runs in a worker thread, so the event loop never waits for it.
"""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.request
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts.email.messages import RenderedEmail
    from dmw.kernel.config import EmailSettings

_ACCEPTED_STATUSES: Final = frozenset({200, 201, 202})


@final
class ResendEmailSender:
    __slots__ = ("_settings",)

    def __init__(self, settings: EmailSettings) -> None:
        self._settings = settings

    @property
    def delivers(self) -> bool:
        return True

    async def send(self, email: RenderedEmail) -> None:
        await asyncio.to_thread(self._post, email)

    def _post(self, email: RenderedEmail) -> None:
        body = json.dumps(
            {
                "from": self._settings.from_address,
                "to": [email.to],
                "subject": email.subject,
                "text": email.text,
                "html": email.html,
            }
        ).encode("utf-8")
        request = urllib.request.Request(  # noqa: S310 - the URL is configured http(s)
            f"{self._settings.resend_api_url.rstrip('/')}/emails",
            data=body,
            method="POST",
            headers={"Content-Type": "application/json", "User-Agent": "dmw-server"},
        )
        request.add_unredirected_header(
            "Authorization", f"Bearer {self._settings.resend_api_key.get_secret_value()}"
        )
        try:
            with urllib.request.urlopen(  # noqa: S310 - see above
                request, timeout=self._settings.request_timeout_seconds
            ) as response:
                status = int(response.status)
        except urllib.error.HTTPError as error:
            status = error.code
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise _failed(status=None, reason=type(error).__name__) from None
        if status not in _ACCEPTED_STATUSES:
            raise _failed(status=status, reason="refused")


def _failed(*, status: int | None, reason: str) -> DmwError:
    return DmwError(
        ErrorCode.DEPENDENCY_UNAVAILABLE,
        "The mail service did not take the email"
        + (f" (HTTP {status})." if status is not None else f" ({reason})."),
        details={"dependency": "resend", "status": status, "reason": reason},
    )
