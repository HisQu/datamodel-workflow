"""Review requests over the document-collection port (`content_review_requests`).

One record per request, with its state history (curation-ui.md CU-10). A replace expects
the stored revision, so two people answering one request cannot both win.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.persistence.record_support import require_inserted
from dmw.content.reviews.requests import (
    RequestStateChange,
    ReviewRequest,
    ReviewRequestId,
    ReviewRequestState,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

REVIEW_REQUESTS_COLLECTION_NAME: Final = "content_review_requests"


class _StateChangeDocument(StoredDocument):
    state: ReviewRequestState
    actor: uuid.UUID
    at: datetime
    reason: str


class _RequestDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    change_set_id: uuid.UUID
    asked_by: uuid.UUID
    asked: uuid.UUID
    unit_keys: tuple[str, ...]
    note: str
    state: ReviewRequestState
    at: datetime
    history: tuple[_StateChangeDocument, ...]
    revision: int


@final
class MongoReviewRequestRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="change_set_at",
            keys=(("change_set_id", SortDirection.ASCENDING), ("at", SortDirection.ASCENDING)),
        ),
        IndexDefinition(
            name="asked_state",
            keys=(("asked", SortDirection.ASCENDING), ("state", SortDirection.ASCENDING)),
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, request: ReviewRequest) -> None:
        outcome = await self._collection.insert_one(_document(request).to_document())
        require_inserted(outcome, "review_request")

    async def find(self, request_id: ReviewRequestId) -> ReviewRequest | None:
        document = await self._collection.find_one({"_id": request_id.value})
        return None if document is None else _request(document)

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewRequest]:
        documents = await self._collection.find_many(
            {"change_set_id": change_set_id.value},
            sort=[("at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_request(document) for document in documents]

    async def list_open_to(self, user: UserId, limit: int) -> list[ReviewRequest]:
        documents = await self._collection.find_many(
            {"asked": user.value, "state": ReviewRequestState.OPEN.value},
            sort=[("at", SortDirection.DESCENDING), ("_id", SortDirection.ASCENDING)],
            limit=limit,
        )
        return [_request(document) for document in documents]

    async def replace(self, request: ReviewRequest) -> None:
        document = _document(request).to_document()
        key = document.pop("_id")
        replaced = await self._collection.update_one(
            {"_id": key, "revision": request.revision - 1}, {"$set": document}
        )
        if not replaced:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The review request changed meanwhile; read it again.",
                details={"request_id": str(request.request_id)},
            )


def _document(request: ReviewRequest) -> _RequestDocument:
    return _RequestDocument(
        id=request.request_id.value,
        change_set_id=request.change_set_id.value,
        asked_by=request.asked_by.value,
        asked=request.asked.value,
        unit_keys=request.unit_keys,
        note=request.note,
        state=request.state,
        at=request.at,
        history=tuple(
            _StateChangeDocument(
                state=change.state, actor=change.actor.value, at=change.at, reason=change.reason
            )
            for change in request.history
        ),
        revision=request.revision,
    )


def _request(document: Document) -> ReviewRequest:
    stored = _RequestDocument.from_document(document)
    return ReviewRequest(
        request_id=ReviewRequestId(stored.id),
        change_set_id=ChangeSetId(stored.change_set_id),
        asked_by=UserId(stored.asked_by),
        asked=UserId(stored.asked),
        unit_keys=stored.unit_keys,
        note=stored.note,
        state=stored.state,
        at=stored.at,
        history=tuple(
            RequestStateChange(
                state=change.state, actor=UserId(change.actor), at=change.at, reason=change.reason
            )
            for change in stored.history
        ),
        revision=stored.revision,
    )
