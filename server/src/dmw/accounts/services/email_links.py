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
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from datetime import timedelta

    from dmw.accounts.domain.users import User
    from dmw.accounts.persistence.ports.identity import EmailTokenRecords
    from dmw.accounts.ports import Clock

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
        tokens: EmailTokenRecords,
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

    async def issue_link(self, user: User, purpose: EmailTokenPurpose) -> str:
        """A new token of `purpose` as a page link. The user's older pending ones keep
        working until they expire or one of them is used (`finish`), so a person who asked
        twice can use either mail (Johannes, 4 Nov). It carries the user's credential
        generation as read: a later credential voids it."""
        now = self._clock.now()
        token = SecretToken.issue(purpose.token_purpose)
        await self._tokens.insert(
            EmailToken(
                id=EmailTokenId.generate(),
                user_id=user.id,
                purpose=purpose,
                stored_state=EmailTokenState.PENDING,
                issued_at=now,
                expires_at=now + self._lifetime,
                finished_at=None,
                credential_generation=user.credential_generation,
            ),
            token.digest(),
        )
        return self._links.page(f"{_PAGES[purpose]}?token={quote(token.value, safe='')}")

    async def check(self, token: SecretToken, purpose: EmailTokenPurpose) -> EmailToken:
        """The usable token of `purpose`, without using it; `EMAIL_LINK_INVALID` if none."""
        found = (
            await self._tokens.find_by_digest(token.digest())
            if token.has_purpose(purpose.token_purpose)
            else None
        )
        if (
            found is None
            or found.purpose is not purpose
            or found.observed_state(self._clock.now()) is not EmailTokenState.PENDING
        ):
            raise email_link_invalid()
        return found

    async def finish(self, token: EmailToken) -> None:
        """Mark a checked token used once its proof is written, and supersede the user's
        other pending tokens of its purpose: one use ends them all. The proof's credential
        generation already keeps any of them from proving twice; a concurrent use or its
        expiry meanwhile leaves it finished or unusable all the same."""
        now = self._clock.now()
        await self._tokens.finish_pending(token.id, now=now)
        await self._tokens.supersede_pending(token.user_id, token.purpose, now=now)
