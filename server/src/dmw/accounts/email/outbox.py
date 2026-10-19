"""`EmailOutbox`: renders a mail and sends it in the background.

The request that causes a mail never waits for the mail service and never fails because
of it (v1 sent synchronously inside the request). A failed send is logged with the
template and the error code only: no recipient, no link.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.email.templates import render_email
from dmw.kernel.errors import DmwError
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from dmw.accounts.email.messages import OutgoingEmail, RenderedEmail
    from dmw.accounts.ports import EmailSender

_logger: Final = logging.getLogger(__name__)


@final
class EmailOutbox:
    __slots__ = ("_installation_name", "_link_lifetime_minutes", "_pending", "_sender")

    def __init__(
        self, sender: EmailSender, *, installation_name: str, link_lifetime_minutes: int
    ) -> None:
        self._sender = sender
        self._installation_name = installation_name
        self._link_lifetime_minutes = link_lifetime_minutes
        self._pending: Final[set[asyncio.Task[None]]] = set()

    @property
    def delivers(self) -> bool:
        """True if mail really leaves the server (sender `resend`)."""
        return self._sender.delivers

    def submit(self, email: OutgoingEmail) -> None:
        """Start sending `email` and return at once. Call from the event loop."""
        rendered = render_email(
            email,
            installation_name=self._installation_name,
            link_lifetime_minutes=self._link_lifetime_minutes,
        )
        task = asyncio.get_running_loop().create_task(self._send(rendered))
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    async def wait_until_sent(self, timeout_seconds: float | None = None) -> None:
        """Wait for the mails submitted so far: in tests, and at shutdown."""
        if not self._pending:
            return
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(
                asyncio.gather(*self._pending, return_exceptions=True), timeout=timeout_seconds
            )

    async def _send(self, rendered: RenderedEmail) -> None:
        template = rendered.template.value
        try:
            await self._sender.send(rendered)
        except DmwError as error:
            _logger.warning(
                "An email was not sent",
                extra=log_fields(email_template=template, error_code=error.code.identifier),
            )
        except Exception:
            _logger.exception(
                "An email was not sent: unexpected failure",
                extra=log_fields(email_template=template),
            )
