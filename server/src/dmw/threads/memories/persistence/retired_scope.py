"""What the release before J-01 (a) stored and nothing reads any more: a memory's `scope`
in `threads_memories`, and each project's agent policy for project memories in
`threads_memory_policies`. Only `upgrades/personal_only.py` uses this, and it goes with it."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Literal, final

from pydantic import Field

from dmw.kernel.ids import MemoryId, ProjectId, UserId
from dmw.kernel.persistence.documents import SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.memories.persistence.memories import MEMORIES_COLLECTION_NAME

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

RETIRED_POLICIES_COLLECTION_NAME: Final = "threads_memory_policies"

type RetiredScope = Literal["project", "personal"]


class _ScopedMemory(StoredDocument):
    """The fields read of a memory that still holds the retired scope."""

    memory_id: uuid.UUID = Field(alias="_id")
    scope: RetiredScope
    project_id: uuid.UUID
    owner_user_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class ScopedMemory:
    memory_id: MemoryId
    project_id: ProjectId
    owner: UserId
    """Its author: the person who kept it, or the host whose agent saved it."""
    scope: RetiredScope


@final
class RetiredMemoryScope:
    __slots__ = ("_memories", "_policies")

    def __init__(self, connection: DatabaseConnection) -> None:
        self._memories: DocumentCollection = connection.document_collection(
            MEMORIES_COLLECTION_NAME
        )
        self._policies: DocumentCollection = connection.document_collection(
            RETIRED_POLICIES_COLLECTION_NAME
        )

    async def scoped_memories(self) -> list[ScopedMemory]:
        """Every memory that still holds a scope, oldest ID first."""
        found = await self._memories.find_many(
            {"scope": {"$exists": True}},
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
            fields=("scope", "project_id", "owner_user_id"),
        )
        return [
            ScopedMemory(
                memory_id=MemoryId(stored.memory_id),
                project_id=ProjectId(stored.project_id),
                owner=UserId(stored.owner_user_id),
                scope=stored.scope,
            )
            for stored in (_ScopedMemory.from_document(document) for document in found)
        ]

    async def remove_scope(self, memory: ScopedMemory) -> None:
        """Only the field it read: a memory deleted or rescoped meanwhile is left alone."""
        await self._memories.update_one(
            {"_id": memory.memory_id.value, "scope": memory.scope}, {"$unset": {"scope": ""}}
        )

    async def project_policies(self) -> int:
        return await self._policies.count({})

    async def remove_project_policies(self) -> None:
        await self._policies.delete_many({})
