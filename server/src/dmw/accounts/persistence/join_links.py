"""Join links collection (#192.2). It stores the SHA-256 of each link's secret, never the
secret, as the invitations collection does."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.domain.identifiers import GroupId, JoinLinkId
from dmw.accounts.domain.join_links import JoinLink
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.accounts.domain.credentials import TokenDigest
    from dmw.kernel.persistence.documents import Document, DocumentCollection

JOIN_LINKS_COLLECTION_NAME: Final = "accounts_join_links"

JOIN_LINK_INDEXES: Final = (
    IndexDefinition(
        name="token_digest_unique",
        keys=(("token_digest", SortDirection.ASCENDING),),
        unique=True,
    ),
    IndexDefinition(
        name="project_made_at",
        keys=(("project_id", SortDirection.ASCENDING), ("made_at", SortDirection.DESCENDING)),
    ),
)


class _JoinLinkDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    token_digest: str
    project_id: uuid.UUID
    group_id: uuid.UUID
    made_by: uuid.UUID
    made_at: datetime
    expires_at: datetime
    maximum_uses: int
    uses: int
    revoked_by: uuid.UUID | None
    revoked_at: datetime | None
    reserved: list[uuid.UUID] = Field(default_factory=list)
    """Accounts holding a use while their join is checked."""
    joined: list[uuid.UUID] = Field(default_factory=list)
    """Accounts whose join was made final. `uses` is both lists' length, kept for the condition."""


def _link_from(document: Document) -> JoinLink:
    stored = _JoinLinkDocument.from_document(document)
    return JoinLink(
        id=JoinLinkId(stored.id),
        project_id=ProjectId(stored.project_id),
        group_id=GroupId(stored.group_id),
        made_by=UserId(stored.made_by),
        made_at=stored.made_at,
        expires_at=stored.expires_at,
        maximum_uses=stored.maximum_uses,
        uses=stored.uses,
        revoked_by=UserId(stored.revoked_by) if stored.revoked_by is not None else None,
        revoked_at=stored.revoked_at,
        reserved=frozenset(UserId(user) for user in stored.reserved),
        joined=frozenset(UserId(user) for user in stored.joined),
    )


class JoinLinkRepository:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, link: JoinLink, token_digest: TokenDigest) -> None:
        document = _JoinLinkDocument(
            id=link.id.value,
            token_digest=token_digest.hexadecimal,
            project_id=link.project_id.value,
            group_id=link.group_id.value,
            made_by=link.made_by.value,
            made_at=link.made_at,
            expires_at=link.expires_at,
            maximum_uses=link.maximum_uses,
            uses=link.uses,
            revoked_by=None,
            revoked_at=None,
        )
        await self._collection.insert_one(document.to_document())

    async def find_by_token_digest(self, token_digest: TokenDigest) -> JoinLink | None:
        document = await self._collection.find_one({"token_digest": token_digest.hexadecimal})
        return _link_from(document) if document is not None else None

    async def find_by_id(self, link_id: JoinLinkId) -> JoinLink | None:
        document = await self._collection.find_one({"_id": link_id.value})
        return _link_from(document) if document is not None else None

    async def list_for(self, project_id: ProjectId) -> list[JoinLink]:
        """The project's links, newest first."""
        documents = await self._collection.find_many(
            {"project_id": project_id.value},
            sort=(("made_at", SortDirection.DESCENDING),),
            limit=None,
        )
        return [_link_from(document) for document in documents]

    async def reserve(self, link: JoinLink, user_id: UserId, *, now: datetime) -> bool:
        """Reserve one use for `user_id`, in one conditional write: only while the link is
        unrevoked, unexpired at `now`, has a use left and the account holds none. Of concurrent
        calls, at most its remaining uses succeed, one per account."""
        return await self._collection.update_one(
            {
                "_id": link.id.value,
                "revoked_at": None,
                "expires_at": {"$gt": now},
                "uses": {"$lt": link.maximum_uses},
                "reserved": {"$ne": user_id.value},
                "joined": {"$ne": user_id.value},
            },
            {"$inc": {"uses": 1}, "$push": {"reserved": user_id.value}},
        )

    async def admit(self, link_id: JoinLinkId, user_id: UserId, *, now: datetime) -> bool:
        """Make the account's reserved join final, in one conditional write: only while the
        link is still unrevoked and unexpired at `now`. A revocation is ordered against it on
        the same document: whichever is written first wins."""
        return await self._collection.update_one(
            {
                "_id": link_id.value,
                "revoked_at": None,
                "expires_at": {"$gt": now},
                "reserved": user_id.value,
            },
            {"$pull": {"reserved": user_id.value}, "$push": {"joined": user_id.value}},
        )

    async def release_reservation(self, link_id: JoinLinkId, user_id: UserId) -> bool:
        """Give back a reserved use whose join was refused before it was made final."""
        return await self._collection.update_one(
            {"_id": link_id.value, "reserved": user_id.value},
            {"$inc": {"uses": -1}, "$pull": {"reserved": user_id.value}},
        )

    async def release_admission(self, link_id: JoinLinkId, user_id: UserId) -> bool:
        """Give back an admitted use whose membership was definitely not written."""
        return await self._collection.update_one(
            {"_id": link_id.value, "joined": user_id.value},
            {"$inc": {"uses": -1}, "$pull": {"joined": user_id.value}},
        )

    async def revoke(self, link_id: JoinLinkId, *, by: UserId, now: datetime) -> bool:
        """Revoke an unrevoked link; false if it is revoked already."""
        return await self._collection.update_one(
            {"_id": link_id.value, "revoked_at": None},
            {"$set": {"revoked_at": now, "revoked_by": by.value}},
        )

    async def delete_all_in(self, project_id: ProjectId) -> int:
        return await self._collection.delete_many({"project_id": project_id.value})
