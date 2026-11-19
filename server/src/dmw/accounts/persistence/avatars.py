"""People's pictures: at most one per account, keyed by the account's ID.

Kept apart from the user record, so reading an account never loads a picture.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.avatars import AvatarPicture
from dmw.kernel.ids import UserId
from dmw.kernel.images import PictureMediaType
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

AVATARS_COLLECTION_NAME: Final = "accounts_avatars"
AVATAR_INDEXES: Final[tuple[IndexDefinition, ...]] = ()
"""None beyond `_id`: every read and write names the account."""


class _AvatarDocument(StoredDocument):
    user_id: uuid.UUID = Field(alias="_id")
    media_type: PictureMediaType
    content: bytes
    version: str
    updated_at: datetime


def _picture_from(document: Document) -> AvatarPicture:
    stored = _AvatarDocument.from_document(document)
    return AvatarPicture(
        user_id=UserId(stored.user_id),
        media_type=stored.media_type,
        content=stored.content,
        version=stored.version,
        updated_at=stored.updated_at,
    )


class AvatarRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def replace(self, picture: AvatarPicture) -> None:
        """Store `picture` as the account's one picture, replacing any before it."""
        fields = _AvatarDocument(
            user_id=picture.user_id.value,
            media_type=picture.media_type,
            content=picture.content,
            version=picture.version,
            updated_at=picture.updated_at,
        ).to_document()
        key = {"_id": fields.pop("_id")}
        # The port has no upsert: update, else insert; a concurrent first upload makes
        # the insert a duplicate, and the update after it wins.
        if await self._collection.update_one(key, {"$set": fields}):
            return
        if await self._collection.insert_one(key | fields) is InsertOutcome.DUPLICATE_KEY:
            await self._collection.update_one(key, {"$set": fields})

    async def find(self, user_id: UserId) -> AvatarPicture | None:
        document = await self._collection.find_one({"_id": user_id.value})
        return _picture_from(document) if document is not None else None

    async def remove(self, user_id: UserId) -> bool:
        """False if the account had no picture."""
        return await self._collection.delete_one({"_id": user_id.value})
