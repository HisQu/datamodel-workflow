"""Email tokens collection. It stores the SHA-256 of each token, never the token."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.email_tokens import EmailToken, EmailTokenPurpose, EmailTokenState
from dmw.accounts.domain.identifiers import EmailTokenId
from dmw.accounts.domain.users import INITIAL_CREDENTIAL_GENERATION
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.accounts.domain.credentials import TokenDigest
    from dmw.kernel.persistence.documents import Document, DocumentCollection

EMAIL_TOKENS_COLLECTION_NAME: Final = "accounts_email_tokens"

EMAIL_TOKEN_INDEXES: Final = (
    IndexDefinition(
        name="token_digest_unique", keys=(("token_digest", SortDirection.ASCENDING),), unique=True
    ),
    IndexDefinition(
        name="user_purpose_state",
        keys=(
            ("user_id", SortDirection.ASCENDING),
            ("purpose", SortDirection.ASCENDING),
            ("stored_state", SortDirection.ASCENDING),
        ),
    ),
    IndexDefinition(
        # Housekeeping only; expiry is decided by `EmailToken.observed_state`.
        name="expires_at_ttl",
        keys=(("expires_at", SortDirection.ASCENDING),),
        expire_after_seconds=0,
    ),
)


class _EmailTokenDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    token_digest: str
    user_id: uuid.UUID
    purpose: EmailTokenPurpose
    stored_state: EmailTokenState
    issued_at: datetime
    expires_at: datetime
    finished_at: datetime | None
    credential_generation: int = INITIAL_CREDENTIAL_GENERATION
    """Tokens stored before credential generations existed have none: the initial one."""


def _token_from(document: Document) -> EmailToken:
    stored = _EmailTokenDocument.from_document(document)
    return EmailToken(
        id=EmailTokenId(stored.id),
        user_id=UserId(stored.user_id),
        purpose=stored.purpose,
        stored_state=stored.stored_state,
        issued_at=stored.issued_at,
        expires_at=stored.expires_at,
        finished_at=stored.finished_at,
        credential_generation=stored.credential_generation,
    )


class EmailTokenRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def supersede_pending(
        self, user_id: UserId, purpose: EmailTokenPurpose, *, now: datetime
    ) -> int:
        """Mark the user's pending tokens of `purpose` superseded, once one of them is used."""
        return await self._collection.update_many(
            {
                "user_id": user_id.value,
                "purpose": purpose.value,
                "stored_state": EmailTokenState.PENDING.value,
            },
            {"$set": {"stored_state": EmailTokenState.SUPERSEDED.value, "finished_at": now}},
        )

    async def insert(self, token: EmailToken, token_digest: TokenDigest) -> None:
        document = _EmailTokenDocument(
            id=token.id.value,
            token_digest=token_digest.hexadecimal,
            user_id=token.user_id.value,
            purpose=token.purpose,
            stored_state=token.stored_state,
            issued_at=token.issued_at,
            expires_at=token.expires_at,
            finished_at=token.finished_at,
            credential_generation=token.credential_generation,
        )
        if await self._collection.insert_one(document.to_document()) is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A new email token is not unique.")

    async def finish_pending(self, token_id: EmailTokenId, *, now: datetime) -> None:
        """Mark the token used if it is still pending; otherwise leave it as it is."""
        await self._collection.update_one(
            {"_id": token_id.value, "stored_state": EmailTokenState.PENDING.value},
            {"$set": {"stored_state": EmailTokenState.USED.value, "finished_at": now}},
        )

    async def find_by_digest(self, token_digest: TokenDigest) -> EmailToken | None:
        document = await self._collection.find_one({"token_digest": token_digest.hexadecimal})
        return _token_from(document) if document is not None else None
