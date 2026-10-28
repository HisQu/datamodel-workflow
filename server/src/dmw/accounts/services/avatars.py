"""People's pictures (F14): each person sets and removes their own; anyone signed in sees
them, as they see display names."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.avatars import avatar_picture

if TYPE_CHECKING:
    from dmw.accounts.domain.avatars import AvatarPicture
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.ports.identity import AvatarRecords
    from dmw.accounts.ports import Clock
    from dmw.kernel.ids import UserId


@final
class AvatarService:
    __slots__ = ("_avatars", "_clock")

    def __init__(self, *, avatars: AvatarRecords, clock: Clock) -> None:
        self._avatars = avatars
        self._clock = clock

    async def replace(self, principal: Principal, content: bytes) -> AvatarPicture:
        """Make `content` the principal's picture. Raises `CONTENT_LIMIT_EXCEEDED` or
        `INVALID_VALUE` for a picture the rule refuses (`domain.avatars`)."""
        picture = avatar_picture(principal.user_id, content, at=self._clock.now())
        await self._avatars.replace(picture)
        return picture

    async def remove(self, principal: Principal) -> None:
        """Remove the principal's picture; nothing to do if there is none."""
        await self._avatars.remove(principal.user_id)

    async def picture_of(self, user_id: UserId) -> AvatarPicture | None:
        """The account's picture, for any signed-in reader; None if it has none."""
        return await self._avatars.find(user_id)
