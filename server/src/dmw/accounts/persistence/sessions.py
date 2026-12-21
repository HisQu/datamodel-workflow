"""Sessions collection. It stores the SHA-256 of each token, never the token."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.identifiers import SessionId
from dmw.accounts.domain.sessions import (
    AuthenticationMethod,
    Session,
    SessionState,
    SessionTransport,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.accounts.domain.credentials import TokenDigest
    from dmw.kernel.persistence.documents import Document, DocumentCollection

SESSIONS_COLLECTION_NAME: Final = "accounts_sessions"

SESSION_INDEXES: Final = (
    IndexDefinition(
        name="token_digest_unique",
        keys=(("token_digest", SortDirection.ASCENDING),),
        unique=True,
    ),
    IndexDefinition(
        name="user_state",
        keys=(("user_id", SortDirection.ASCENDING), ("stored_state", SortDirection.ASCENDING)),
    ),
    IndexDefinition(
        # Housekeeping only: MongoDB deletes a session about a minute after it expires.
        # Expiry itself is decided by `Session.observed_state`, not by deletion.
        name="expires_at_ttl",
        keys=(("expires_at", SortDirection.ASCENDING),),
        expire_after_seconds=0,
    ),
)


class _SessionDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    token_digest: str
    user_id: uuid.UUID
    transport: SessionTransport
    authentication_method: AuthenticationMethod
    stored_state: SessionState
    started_at: datetime
    expires_at: datetime
    finished_at: datetime | None


def _session_from(document: Document) -> Session:
    stored = _SessionDocument.from_document(document)
    return Session(
        id=SessionId(stored.id),
        user_id=UserId(stored.user_id),
        transport=stored.transport,
        authentication_method=stored.authentication_method,
        stored_state=stored.stored_state,
        started_at=stored.started_at,
        expires_at=stored.expires_at,
        finished_at=stored.finished_at,
    )


class SessionRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, session: Session, token_digest: TokenDigest) -> None:
        document = _SessionDocument(
            id=session.id.value,
            token_digest=token_digest.hexadecimal,
            user_id=session.user_id.value,
            transport=session.transport,
            authentication_method=session.authentication_method,
            stored_state=session.stored_state,
            started_at=session.started_at,
            expires_at=session.expires_at,
            finished_at=session.finished_at,
        )
        outcome = await self._collection.insert_one(document.to_document())
        if outcome is InsertOutcome.DUPLICATE_KEY:
            # 256 random bits do not collide; if they did, the session must not start.
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A new session token is not unique.")

    async def find_by_token_digest(self, token_digest: TokenDigest) -> Session | None:
        document = await self._collection.find_one({"token_digest": token_digest.hexadecimal})
        return _session_from(document) if document is not None else None

    async def find_by_id(self, session_id: SessionId) -> Session | None:
        document = await self._collection.find_one({"_id": session_id.value})
        return _session_from(document) if document is not None else None

    async def finish(
        self, session_id: SessionId, *, target: SessionState, now: datetime
    ) -> Session | None:
        """Move an active, unexpired session to `target`; None if it is not one now."""
        document = await self._collection.find_one_and_update(
            {
                "_id": session_id.value,
                "stored_state": SessionState.ACTIVE.value,
                "expires_at": {"$gt": now},
            },
            {"$set": {"stored_state": target.value, "finished_at": now}},
        )
        return _session_from(document) if document is not None else None

    async def finish_all_of_user(
        self, user_id: UserId, *, target: SessionState, now: datetime
    ) -> int:
        return await self._collection.update_many(
            {
                "user_id": user_id.value,
                "stored_state": SessionState.ACTIVE.value,
                "expires_at": {"$gt": now},
            },
            {"$set": {"stored_state": target.value, "finished_at": now}},
        )

    async def finish_others_of_user(
        self, user_id: UserId, *, keep: SessionId, target: SessionState, now: datetime
    ) -> int:
        return await self._collection.update_many(
            {
                "_id": {"$ne": keep.value},
                "user_id": user_id.value,
                "stored_state": SessionState.ACTIVE.value,
                "expires_at": {"$gt": now},
            },
            {"$set": {"stored_state": target.value, "finished_at": now}},
        )
