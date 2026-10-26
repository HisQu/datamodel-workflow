"""Links that accounts puts into mails, and the one-time tokens some of them carry.

Links point at the web app under the one public origin (Q-35, Q-65), on the pages that
carried v1's screens: `/verify?token=`, `/reset?token=`, `/login`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final
from urllib.parse import quote

from dmw.accounts.domain.credentials import SecretToken
from dmw.accounts.domain.email_tokens import EmailToken, EmailTokenPurpose, EmailTokenState
from dmw.accounts.domain.identifiers import EmailTokenId
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from datetime import datetime, timedelta

    from dmw.accounts.persistence.email_tokens import EmailTokenRepository
    from dmw.accounts.ports import Clock
    from dmw.kernel.ids import UserId

_PAGES: Final = {
    EmailTokenPurpose.VERIFY_EMAIL: "/verify",
    EmailTokenPurpose.RESET_PASSWORD: "/reset",
}
SIGN_IN_PAGE: Final = "/login"
APP_START_PAGE: Final = "/"


@dataclass(frozen=True, slots=True)
class WebAppLinks:
    """Absolute links into the web app. Without a public origin they are relative paths,
    which only the `none` sender ever sees."""

    public_origin: str

    def page(self, path: str) -> str:
        return f"{self.public_origin}{path}"


def email_link_invalid() -> DmwError:
    # One answer for unknown, used, superseded and expired links, and for a link of the
    # wrong kind: none of them tells anything to someone guessing.
    return DmwError(
        ErrorCode.EMAIL_LINK_INVALID,
        "This link does not work (any more). Ask for a new one.",
    )


@final
class EmailTokenIssuer:
    __slots__ = ("_clock", "_lifetime", "_links", "_tokens")

    def __init__(
        self,
        *,
        tokens: EmailTokenRepository,
        clock: Clock,
        lifetime: timedelta,
        links: WebAppLinks,
    ) -> None:
        self._tokens = tokens
        self._clock = clock
        self._lifetime = lifetime
        self._links = links

    @property
    def links(self) -> WebAppLinks:
        return self._links

    async def issue_link(self, user_id: UserId, purpose: EmailTokenPurpose) -> str:
        """A new token of `purpose`, superseding the user's older ones, as a page link."""
        now = await self.withdraw(user_id, purpose)
        token = SecretToken.issue(purpose.token_purpose)
        await self._tokens.insert(
            EmailToken(
                id=EmailTokenId.generate(),
                user_id=user_id,
                purpose=purpose,
                stored_state=EmailTokenState.PENDING,
                issued_at=now,
                expires_at=now + self._lifetime,
                finished_at=None,
            ),
            token.digest(),
        )
        return self._links.page(f"{_PAGES[purpose]}?token={quote(token.value, safe='')}")

    async def withdraw(self, user_id: UserId, purpose: EmailTokenPurpose) -> datetime:
        """Supersede the user's pending tokens of `purpose`; return when that happened."""
        now = self._clock.now()
        await self._tokens.supersede_pending(user_id, purpose, now=now)
        return now

    async def holder(self, token: SecretToken, purpose: EmailTokenPurpose) -> UserId:
        """Whose token of `purpose` this is, without using it; `EMAIL_LINK_INVALID` if none."""
        found = (
            await self._tokens.find_by_digest(token.digest())
            if token.has_purpose(purpose.token_purpose)
            else None
        )
        if found is None or found.purpose is not purpose:
            raise email_link_invalid()
        return found.user_id

    async def use(self, token: SecretToken, purpose: EmailTokenPurpose) -> EmailToken:
        """Use the token once; `EMAIL_LINK_INVALID` if it is not a usable one of `purpose`."""
        if not token.has_purpose(purpose.token_purpose):
            raise email_link_invalid()
        used = await self._tokens.use(token.digest(), purpose, now=self._clock.now())
        if used is None:
            raise email_link_invalid()
        return used
