"""What a person changes in their own account (F82, #338): the writes of `OwnAccountService`,
on the users collection. Administration's writes (state, role) stay in `users.py`."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from dmw.accounts.domain.values import DisplayName
    from dmw.kernel.ids import UserId
    from dmw.kernel.persistence.documents import DocumentCollection


@final
class OwnAccountRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def change_display_name(self, user_id: UserId, name: DisplayName) -> bool:
        """Set the name the account is shown by, and nothing else; false if there is no
        such account."""
        return await self._collection.update_one(
            {"_id": user_id.value}, {"$set": {"display_name": name.text}}
        )
