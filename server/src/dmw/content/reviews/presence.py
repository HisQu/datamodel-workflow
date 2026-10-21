"""Who has a review open, and which unit they look at (curation-ui.md CU-10, presence).

Presence is never stored (CU invariant 4). The review page sends a heartbeat while it is
open; an entry lives for `PRESENCE_LIFETIME` after its last heartbeat and is forgotten
then. It is held in the server process's memory: a few bytes per open page, nothing to
clean up, and no service of its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final, final

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.ids import ChangeSetId, UserId

PRESENCE_LIFETIME: Final = timedelta(seconds=45)
"""Three missed heartbeats of the web app (every 15 seconds) and the entry is gone."""


@dataclass(frozen=True, slots=True)
class Presence:
    user: UserId
    unit_key: str | None
    """The unit the person focuses; `None` if not known."""
    since: datetime
    """When this person opened the review, as far as this server process knows."""
    seen_at: datetime


@final
class ReviewPresence:
    """The open review pages of one server process, by change set."""

    __slots__ = ("_now", "_pages")

    def __init__(self, now: Callable[[], datetime]) -> None:
        self._now = now
        self._pages: dict[ChangeSetId, dict[UserId, Presence]] = {}

    def beat(
        self, change_set_id: ChangeSetId, user: UserId, unit_key: str | None
    ) -> tuple[Presence, ...]:
        """Record that `user` has the review open at `unit_key`; everyone present, in order
        of arrival."""
        now = self._now()
        self._forget_expired(now)
        present = self._pages.setdefault(change_set_id, {})
        previous = present.get(user)
        present[user] = Presence(
            user=user,
            unit_key=unit_key,
            since=previous.since if previous is not None else now,
            seen_at=now,
        )
        return tuple(sorted(present.values(), key=lambda entry: entry.since))

    def leave(self, change_set_id: ChangeSetId, user: UserId) -> None:
        present = self._pages.get(change_set_id)
        if present is not None:
            present.pop(user, None)
            if not present:
                del self._pages[change_set_id]

    def _forget_expired(self, now: datetime) -> None:
        for change_set_id in tuple(self._pages):
            present = self._pages[change_set_id]
            expired = [u for u, entry in present.items() if now - entry.seen_at > PRESENCE_LIFETIME]
            for user in expired:
                del present[user]
            if not present:
                del self._pages[change_set_id]
