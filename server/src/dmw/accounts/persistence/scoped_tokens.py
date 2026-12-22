"""Scoped tokens collection. It stores the SHA-256 of each token, never the token."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.identifiers import ScopedTokenId
from dmw.accounts.domain.scoped_tokens import ScopedToken, ScopedTokenState, TokenScope
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.accounts.domain.credentials import TokenDigest
    from dmw.accounts.domain.scoped_tokens import TokenScopeFilter
    from dmw.kernel.persistence.documents import Document, DocumentCollection

SCOPED_TOKENS_COLLECTION_NAME: Final = "accounts_scoped_tokens"

SCOPED_TOKEN_INDEXES: Final = (
    IndexDefinition(
        name="token_digest_unique",
        keys=(("token_digest", SortDirection.ASCENDING),),
        unique=True,
    ),
    IndexDefinition(
        name="scope_kind_state",
        keys=(("scope_kind", SortDirection.ASCENDING), ("stored_state", SortDirection.ASCENDING)),
    ),
    IndexDefinition(
        # Housekeeping only: MongoDB deletes a token about a minute after it expires.
        name="expires_at_ttl",
        keys=(("expires_at", SortDirection.ASCENDING),),
        expire_after_seconds=0,
    ),
)


class _ScopedTokenDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    token_digest: str
    user_id: uuid.UUID
    project_id: uuid.UUID
    scope_kind: str
    scope_attributes: dict[str, str]
    stored_state: ScopedTokenState
    issued_at: datetime
    expires_at: datetime
    revoked_at: datetime | None


def _token_from(document: Document) -> ScopedToken:
    stored = _ScopedTokenDocument.from_document(document)
    return ScopedToken(
        id=ScopedTokenId(stored.id),
        user_id=UserId(stored.user_id),
        project_id=ProjectId(stored.project_id),
        scope=TokenScope(kind=stored.scope_kind, attributes=stored.scope_attributes),
        stored_state=stored.stored_state,
        issued_at=stored.issued_at,
        expires_at=stored.expires_at,
        revoked_at=stored.revoked_at,
    )


class ScopedTokenRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, token: ScopedToken, token_digest: TokenDigest) -> None:
        document = _ScopedTokenDocument(
            id=token.id.value,
            token_digest=token_digest.hexadecimal,
            user_id=token.user_id.value,
            project_id=token.project_id.value,
            scope_kind=token.scope.kind,
            scope_attributes=dict(token.scope.attributes),
            stored_state=token.stored_state,
            issued_at=token.issued_at,
            expires_at=token.expires_at,
            revoked_at=token.revoked_at,
        )
        if await self._collection.insert_one(document.to_document()) is InsertOutcome.DUPLICATE_KEY:
            # 256 random bits do not collide; if they did, the token must not be issued.
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A new scoped token is not unique.")

    async def find_by_digest(self, token_digest: TokenDigest) -> ScopedToken | None:
        document = await self._collection.find_one({"token_digest": token_digest.hexadecimal})
        return _token_from(document) if document is not None else None

    async def revoke_matching(self, scope_filter: TokenScopeFilter, *, now: datetime) -> int:
        """Revoke every active token whose scope matches; return how many."""
        query: Document = {
            "scope_kind": scope_filter.kind,
            "stored_state": ScopedTokenState.ACTIVE.value,
            "expires_at": {"$gt": now},
        }
        # Attribute names are validated slugs, so they cannot carry query operators.
        query.update(
            {f"scope_attributes.{name}": value for name, value in scope_filter.attributes.items()}
        )
        return await self._collection.update_many(
            query,
            {"$set": {"stored_state": ScopedTokenState.REVOKED.value, "revoked_at": now}},
        )

    async def revoke(self, token_id: ScopedTokenId, *, now: datetime) -> bool:
        return await self._collection.update_one(
            {"_id": token_id.value, "stored_state": ScopedTokenState.ACTIVE.value},
            {"$set": {"stored_state": ScopedTokenState.REVOKED.value, "revoked_at": now}},
        )

    async def revoke_all_of_user(self, user_id: UserId, *, now: datetime) -> int:
        return await self._collection.update_many(
            {"user_id": user_id.value, "stored_state": ScopedTokenState.ACTIVE.value},
            {"$set": {"stored_state": ScopedTokenState.REVOKED.value, "revoked_at": now}},
        )

    async def delete_all_in(self, project_id: ProjectId) -> int:
        return await self._collection.delete_many({"project_id": project_id.value})
