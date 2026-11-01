"""Access requests collection (GS-8): at most one stored-pending request per person, scope and
permission."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.access_requests import AccessRequest, AccessRequestState, RequestReason
from dmw.accounts.domain.identifiers import AccessRequestId, GroupId
from dmw.accounts.domain.permission_sets import Grant
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.kernel.persistence.documents import Document, DocumentCollection

ACCESS_REQUESTS_COLLECTION_NAME: Final = "accounts_access_requests"

ACCESS_REQUEST_INDEXES: Final = (
    IndexDefinition(
        name="pending_request_unique",
        keys=(
            ("requester", SortDirection.ASCENDING),
            ("project_id", SortDirection.ASCENDING),
            ("grant", SortDirection.ASCENDING),
        ),
        unique=True,
        partial_filter={"stored_state": AccessRequestState.PENDING.value},
    ),
    IndexDefinition(
        name="state_requested_at",
        keys=(
            ("stored_state", SortDirection.ASCENDING),
            ("requested_at", SortDirection.DESCENDING),
        ),
    ),
)


class _AccessRequestDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    requester: uuid.UUID
    project_id: uuid.UUID | None
    grant: str
    reason: str
    stored_state: AccessRequestState
    requested_at: datetime
    expires_at: datetime
    decided_by: uuid.UUID | None
    decided_at: datetime | None
    granted_through: uuid.UUID | None


def _request_from(document: Document) -> AccessRequest:
    stored = _AccessRequestDocument.from_document(document)
    return AccessRequest(
        id=AccessRequestId(stored.id),
        requester=UserId(stored.requester),
        project_id=ProjectId(stored.project_id) if stored.project_id is not None else None,
        grant=Grant.parse(stored.grant),
        reason=RequestReason(stored.reason),
        stored_state=stored.stored_state,
        requested_at=stored.requested_at,
        expires_at=stored.expires_at,
        decided_by=UserId(stored.decided_by) if stored.decided_by is not None else None,
        decided_at=stored.decided_at,
        granted_through=(
            GroupId(stored.granted_through) if stored.granted_through is not None else None
        ),
    )


class AccessRequestRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, request: AccessRequest) -> bool:
        """True if written; false if the person has a stored-pending request for the same
        permission in the same scope."""
        document = _AccessRequestDocument(
            id=request.id.value,
            requester=request.requester.value,
            project_id=request.project_id.value if request.project_id is not None else None,
            grant=str(request.grant),
            reason=request.reason.text,
            stored_state=request.stored_state,
            requested_at=request.requested_at,
            expires_at=request.expires_at,
            decided_by=None,
            decided_at=None,
            granted_through=None,
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def find_by_id(self, request_id: AccessRequestId) -> AccessRequest | None:
        document = await self._collection.find_one({"_id": request_id.value})
        return _request_from(document) if document is not None else None

    async def find_stored_pending(
        self, requester: UserId, project_id: ProjectId | None, grant: Grant
    ) -> AccessRequest | None:
        document = await self._collection.find_one(
            {
                "requester": requester.value,
                "project_id": project_id.value if project_id is not None else None,
                "grant": str(grant),
                "stored_state": AccessRequestState.PENDING.value,
            }
        )
        return _request_from(document) if document is not None else None

    async def list_stored_pending(
        self, project_ids: Iterable[ProjectId | None]
    ) -> list[AccessRequest]:
        """The stored-pending requests in these scopes (None: the installation's), oldest
        first."""
        scopes = [
            project_id.value if project_id is not None else None for project_id in project_ids
        ]
        documents = await self._collection.find_many(
            {"stored_state": AccessRequestState.PENDING.value, "project_id": {"$in": scopes}},
            sort=(("requested_at", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_request_from(document) for document in documents]

    async def list_by_requester(self, requester: UserId, *, limit: int) -> list[AccessRequest]:
        """The person's requests, newest first."""
        documents = await self._collection.find_many(
            {"requester": requester.value},
            sort=(("requested_at", SortDirection.DESCENDING),),
            limit=limit,
        )
        return [_request_from(document) for document in documents]

    async def finish_pending(
        self,
        request_id: AccessRequestId,
        *,
        target: AccessRequestState,
        now: datetime,
        decided_by: UserId | None,
        granted_through: GroupId | None = None,
    ) -> bool:
        """Store a transition out of pending, computed by the state machine. Conditional on
        the stored state being pending and on the observed state agreeing: unexpired, unless
        the target is expired. Of concurrent calls, at most one succeeds."""
        expiry_condition = {"$lte": now} if target is AccessRequestState.EXPIRED else {"$gt": now}
        return await self._collection.update_one(
            {
                "_id": request_id.value,
                "stored_state": AccessRequestState.PENDING.value,
                "expires_at": expiry_condition,
            },
            {
                "$set": {
                    "stored_state": target.value,
                    "decided_by": decided_by.value if decided_by is not None else None,
                    "decided_at": now,
                    "granted_through": (
                        granted_through.value if granted_through is not None else None
                    ),
                }
            },
        )

    async def reopen(self, request_id: AccessRequestId, *, decided_by: UserId) -> bool:
        """Undo a grant whose joining failed: back to pending, if it is still that grant."""
        return await self._collection.update_one(
            {
                "_id": request_id.value,
                "stored_state": AccessRequestState.GRANTED.value,
                "decided_by": decided_by.value,
            },
            {
                "$set": {
                    "stored_state": AccessRequestState.PENDING.value,
                    "decided_by": None,
                    "decided_at": None,
                    "granted_through": None,
                }
            },
        )

    async def delete_all_in(self, project_id: ProjectId) -> int:
        return await self._collection.delete_many({"project_id": project_id.value})
