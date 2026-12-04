"""Review subjects over the document-collection port (`content_review_subjects`).

One record per change set, keyed by its ID, so the first claim wins and every later one
reads it (ADR-0026-D3).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.reviews.subjects import ReviewSubject
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, ThreadId
from dmw.kernel.persistence.documents import InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.persistence.documents import Document, DocumentCollection

REVIEW_SUBJECTS_COLLECTION_NAME: Final = "content_review_subjects"


class _SubjectDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    """The change set's ID."""
    thread_id: uuid.UUID
    step_key: str
    claimed_at: datetime


@final
class MongoReviewSubjectRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = ()

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def claim(self, subject: ReviewSubject) -> ReviewSubject:
        document = _SubjectDocument(
            id=subject.change_set_id.value,
            thread_id=subject.thread_id.value,
            step_key=subject.step_key,
            claimed_at=subject.claimed_at,
        )
        outcome = await self._collection.insert_one(document.to_document())
        if outcome is InsertOutcome.INSERTED:
            return subject
        stored = await self.find(subject.change_set_id)
        if stored is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A claimed review subject is missing.")
        return stored

    async def find(self, change_set_id: ChangeSetId) -> ReviewSubject | None:
        document = await self._collection.find_one({"_id": change_set_id.value})
        return None if document is None else _subject(document)

    async def list_of_threads(self, thread_ids: Sequence[ThreadId]) -> list[ReviewSubject]:
        documents = await self._collection.find_many(
            {"thread_id": {"$in": [thread_id.value for thread_id in thread_ids]}},
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_subject(document) for document in documents]


def _subject(document: Document) -> ReviewSubject:
    stored = _SubjectDocument.from_document(document)
    return ReviewSubject(
        change_set_id=ChangeSetId(stored.id),
        thread_id=ThreadId(stored.thread_id),
        step_key=stored.step_key,
        claimed_at=stored.claimed_at,
    )
