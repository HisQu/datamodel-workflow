"""Review marks over the document-collection port (`content_review_marks`).

One record per change set, reviewer and unit; setting or clearing a mark keeps what it was
in the record's history (curation-ui.md CU-5).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.discussions.model import CommentId
from dmw.content.reviews.marks import MarkHistoryEntry, MarkVerdict, ReviewMark
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

REVIEW_MARKS_COLLECTION_NAME: Final = "content_review_marks"


class _HistoryDocument(StoredDocument):
    verdict: MarkVerdict | None
    head: str
    at: datetime


class _MarkDocument(StoredDocument):
    id: str = Field(alias="_id")
    change_set_id: uuid.UUID
    reviewer: uuid.UUID
    unit_key: str
    verdict: MarkVerdict | None
    comment_id: uuid.UUID | None
    head: str
    unit_digest: str
    at: datetime
    history: tuple[_HistoryDocument, ...]


@final
class MongoReviewMarkRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="change_set_reviewer",
            keys=(
                ("change_set_id", SortDirection.ASCENDING),
                ("reviewer", SortDirection.ASCENDING),
            ),
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def store(self, mark: ReviewMark) -> None:
        """Insert the mark, or replace the reviewer's mark on the same unit."""
        document = _document(mark).to_document()
        if await self._collection.insert_one(document) is InsertOutcome.DUPLICATE_KEY:
            key = document.pop("_id")
            await self._collection.update_one({"_id": key}, {"$set": document})

    async def find(
        self, change_set_id: ChangeSetId, reviewer: UserId, unit_key: str
    ) -> ReviewMark | None:
        document = await self._collection.find_one({"_id": _key(change_set_id, reviewer, unit_key)})
        return None if document is None else _mark(document)

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewMark]:
        documents = await self._collection.find_many(
            {"change_set_id": change_set_id.value},
            sort=[("at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_mark(document) for document in documents]


def _key(change_set_id: ChangeSetId, reviewer: UserId, unit_key: str) -> str:
    return f"{change_set_id}|{reviewer}|{unit_key}"


def _document(mark: ReviewMark) -> _MarkDocument:
    return _MarkDocument(
        id=_key(mark.change_set_id, mark.reviewer, mark.unit_key),
        change_set_id=mark.change_set_id.value,
        reviewer=mark.reviewer.value,
        unit_key=mark.unit_key,
        verdict=mark.verdict,
        comment_id=mark.comment_id.value if mark.comment_id is not None else None,
        head=str(mark.head),
        unit_digest=mark.unit_digest,
        at=mark.at,
        history=tuple(
            _HistoryDocument(verdict=entry.verdict, head=str(entry.head), at=entry.at)
            for entry in mark.history
        ),
    )


def _mark(document: Document) -> ReviewMark:
    stored = _MarkDocument.from_document(document)
    return ReviewMark(
        change_set_id=ChangeSetId(stored.change_set_id),
        reviewer=UserId(stored.reviewer),
        unit_key=stored.unit_key,
        verdict=stored.verdict,
        comment_id=CommentId(stored.comment_id) if stored.comment_id is not None else None,
        head=GitObjectId(stored.head),
        unit_digest=stored.unit_digest,
        at=stored.at,
        history=tuple(
            MarkHistoryEntry(verdict=entry.verdict, head=GitObjectId(entry.head), at=entry.at)
            for entry in stored.history
        ),
    )
