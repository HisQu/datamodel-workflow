"""`EmailSender` adapter `none`: no mail leaves the server (local installs).

It keeps the last few mails in memory, so tests can follow a link as a person would. Its
log line names the template only, never the recipient or the link.
"""

from __future__ import annotations

import logging
from collections import deque
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from dmw.accounts.email.messages import RenderedEmail

_logger: Final = logging.getLogger(__name__)
KEPT_EMAILS: Final = 50


@final
class RecordingEmailSender:
    __slots__ = ("_recorded",)

    def __init__(self) -> None:
        self._recorded: Final[deque[RenderedEmail]] = deque(maxlen=KEPT_EMAILS)

    @property
    def delivers(self) -> bool:
        return False

    @property
    def recorded(self) -> tuple[RenderedEmail, ...]:
        """The mails that would have been sent, oldest first, at most `KEPT_EMAILS`."""
        return tuple(self._recorded)

    async def send(self, email: RenderedEmail) -> None:
        self._recorded.append(email)
        _logger.info(
            "Email not sent: accounts.email.sender is 'none'",
            extra=log_fields(email_template=email.template.value),
        )
