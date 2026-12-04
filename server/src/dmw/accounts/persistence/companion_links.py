"""Companion actor links: one live link per account and app, subjects unique per app."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel, Field

from dmw.accounts.domain.companion_links import (
    CompanionActorAlias,
    CompanionActorLink,
    CompanionAppId,
    CompanionLinkState,
)
from dmw.accounts.domain.identifiers import CompanionLinkId
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

COMPANION_LINKS_COLLECTION_NAME: Final = "accounts_companion_links"
COMPANION_REVOCATIONS_COLLECTION_NAME: Final = "accounts_companion_revocations"

COMPANION_LINK_INDEXES: Final = (
    IndexDefinition(
        name="app_subject_unique",
        keys=(("app_id", SortDirection.ASCENDING), ("app_subject", SortDirection.ASCENDING)),
        unique=True,
    ),
    IndexDefinition(
        # One live link per account and app; tombstoned ones stay for history.
        name="one_live_link_per_user_and_app",
        keys=(("app_id", SortDirection.ASCENDING), ("user_id", SortDirection.ASCENDING)),
        unique=True,
        partial_filter={"stored_state": CompanionLinkState.LINKED.value},
    ),
    IndexDefinition(
        name="app_issuer_subject",
        keys=(
            ("app_id", SortDirection.ASCENDING),
            ("issuer", SortDirection.ASCENDING),
            ("app_subject", SortDirection.ASCENDING),
        ),
    ),
    IndexDefinition(name="user", keys=(("user_id", SortDirection.ASCENDING),)),
)

COMPANION_REVOCATION_INDEXES: Final = ()


class _AliasDocument(BaseModel):
    actor_key: str
    recorded_by: uuid.UUID
    recorded_at: datetime
    reason: str


class _CompanionLinkDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    app_id: str
    user_id: uuid.UUID
    app_subject: str
    issuer: str
    stored_state: CompanionLinkState
    linked_at: datetime
    aliases: list[_AliasDocument]
    tombstoned_at: datetime | None
    tombstoned_by: uuid.UUID | None
    tombstone_reason: str | None


def _link_from(document: Document) -> CompanionActorLink:
    stored = _CompanionLinkDocument.from_document(document)
    return CompanionActorLink(
        id=CompanionLinkId(stored.id),
        app_id=CompanionAppId(stored.app_id),
        user_id=UserId(stored.user_id),
        app_subject=stored.app_subject,
        issuer=stored.issuer,
        state=stored.stored_state,
        linked_at=stored.linked_at,
        aliases=tuple(
            CompanionActorAlias(
                actor_key=alias.actor_key,
                recorded_by=UserId(alias.recorded_by),
                recorded_at=alias.recorded_at,
                reason=alias.reason,
            )
            for alias in stored.aliases
        ),
        tombstoned_at=stored.tombstoned_at,
        tombstoned_by=UserId(stored.tombstoned_by) if stored.tombstoned_by else None,
        tombstone_reason=stored.tombstone_reason,
    )


class CompanionLinkRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, link: CompanionActorLink) -> bool:
        """False when a live link of this account, or this subject, exists already."""
        document = _CompanionLinkDocument(
            id=link.id.value,
            app_id=link.app_id.name,
            user_id=link.user_id.value,
            app_subject=link.app_subject,
            issuer=link.issuer,
            stored_state=link.state,
            linked_at=link.linked_at,
            aliases=[],
            tombstoned_at=None,
            tombstoned_by=None,
            tombstone_reason=None,
        )
        return await self._collection.insert_one(document.to_document()) is InsertOutcome.INSERTED

    async def find_live(self, app_id: CompanionAppId, user_id: UserId) -> CompanionActorLink | None:
        document = await self._collection.find_one(
            {
                "app_id": app_id.name,
                "user_id": user_id.value,
                "stored_state": CompanionLinkState.LINKED.value,
            }
        )
        return _link_from(document) if document is not None else None

    async def list_of_user(self, user_id: UserId) -> list[CompanionActorLink]:
        """Every link of the account in any app, live or tombstoned."""
        documents = await self._collection.find_many(
            {"user_id": user_id.value}, sort=(("linked_at", SortDirection.ASCENDING),), limit=None
        )
        return [_link_from(document) for document in documents]

    async def find_by_subject(
        self, app_id: CompanionAppId, *, issuer: str, subject: str
    ) -> CompanionActorLink | None:
        """The link the exact issuer and subject are bound to, live or tombstoned."""
        document = await self._collection.find_one(
            {"app_id": app_id.name, "issuer": issuer, "app_subject": subject}
        )
        return _link_from(document) if document is not None else None

    async def find_by_actor_key(
        self, app_id: CompanionAppId, actor_key: str
    ) -> CompanionActorLink | None:
        """The link whose subject or recorded alias is `actor_key`, live or tombstoned."""
        document = await self._collection.find_one(
            {
                "app_id": app_id.name,
                "$or": [{"app_subject": actor_key}, {"aliases.actor_key": actor_key}],
            }
        )
        return _link_from(document) if document is not None else None

    async def tombstone(
        self, link: CompanionActorLink, *, by: UserId, reason: str, now: datetime
    ) -> CompanionActorLink | None:
        """Tombstone a live link; None if it was tombstoned meanwhile."""
        document = await self._collection.find_one_and_update(
            {"_id": link.id.value, "stored_state": CompanionLinkState.LINKED.value},
            {
                "$set": {
                    "stored_state": CompanionLinkState.TOMBSTONED.value,
                    "tombstoned_at": now,
                    "tombstoned_by": by.value,
                    "tombstone_reason": reason,
                }
            },
        )
        return _link_from(document) if document is not None else None

    async def add_alias(
        self, link: CompanionActorLink, alias: CompanionActorAlias
    ) -> CompanionActorLink:
        document = await self._collection.find_one_and_update(
            {"_id": link.id.value},
            {
                "$push": {
                    "aliases": _AliasDocument(
                        actor_key=alias.actor_key,
                        recorded_by=alias.recorded_by.value,
                        recorded_at=alias.recorded_at,
                        reason=alias.reason,
                    ).model_dump()
                }
            },
        )
        if document is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A companion link vanished while linking.")
        return _link_from(document)


class _RevocationDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    """The DMW account whose engine sessions still have to end."""
    requested_at: datetime


class CompanionRevocationRepository:
    """Engine revocations that are due. A record stays until the engine confirmed it."""

    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def request(self, user_id: UserId, *, now: datetime) -> None:
        # A second request for the same account keeps the first one; both mean the same.
        await self._collection.insert_one(
            _RevocationDocument(id=user_id.value, requested_at=now).to_document()
        )

    async def due(self) -> list[UserId]:
        documents = await self._collection.find_many(
            {}, sort=(("requested_at", SortDirection.ASCENDING),), limit=None
        )
        return [UserId(_RevocationDocument.from_document(item).id) for item in documents]

    async def complete(self, user_id: UserId) -> None:
        await self._collection.delete_one({"_id": user_id.value})
