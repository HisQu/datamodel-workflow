"""Pictures on issues over the document-collection port (`content_discussion_images`, F13).

One document per picture, its bytes beside the facts about it. Listing reads the facts only,
so showing an issue never loads its pictures.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.discussions.model import DiscussionImage, DiscussionImageId, IssueId
from dmw.content.persistence.record_support import require_inserted
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.images import PictureMediaType
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.persistence.documents import DocumentCollection

DISCUSSION_IMAGES_COLLECTION_NAME: Final = "content_discussion_images"
_FACTS: Final = ("project_id", "issue_id", "uploaded_by", "at", "media_type", "sha256")


class _ImageFacts(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    issue_id: uuid.UUID
    uploaded_by: uuid.UUID
    at: datetime
    media_type: PictureMediaType
    sha256: str


class _ImageDocument(_ImageFacts):
    content: bytes


@final
class MongoDiscussionImageRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="issue_at",
            keys=(("issue_id", SortDirection.ASCENDING), ("at", SortDirection.ASCENDING)),
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, image: DiscussionImage, content: bytes) -> None:
        stored = _ImageDocument(
            id=image.image_id.value,
            project_id=image.project_id.value,
            issue_id=image.issue_id.value,
            uploaded_by=image.uploaded_by.value,
            at=image.at,
            media_type=image.media_type,
            sha256=image.sha256,
            content=content,
        )
        require_inserted(await self._collection.insert_one(stored.to_document()), "image")

    async def count_for(self, issue_id: IssueId) -> int:
        return await self._collection.count({"issue_id": issue_id.value})

    async def list_for(self, issue_ids: Sequence[IssueId]) -> list[DiscussionImage]:
        """The pictures on these issues, oldest first, without their bytes."""
        if not issue_ids:
            return []
        documents = await self._collection.find_many(
            {"issue_id": {"$in": [issue_id.value for issue_id in issue_ids]}},
            sort=[("at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
            fields=_FACTS,
        )
        return [_image(_ImageFacts.from_document(document)) for document in documents]

    async def find(self, image_id: DiscussionImageId) -> tuple[DiscussionImage, bytes] | None:
        document = await self._collection.find_one({"_id": image_id.value})
        if document is None:
            return None
        stored = _ImageDocument.from_document(document)
        return _image(stored), stored.content

    async def delete(self, image_id: DiscussionImageId) -> bool:
        return await self._collection.delete_one({"_id": image_id.value})


def _image(stored: _ImageFacts) -> DiscussionImage:
    return DiscussionImage(
        image_id=DiscussionImageId(stored.id),
        issue_id=IssueId(stored.issue_id),
        project_id=ProjectId(stored.project_id),
        uploaded_by=UserId(stored.uploaded_by),
        at=stored.at,
        media_type=stored.media_type,
        sha256=stored.sha256,
    )
