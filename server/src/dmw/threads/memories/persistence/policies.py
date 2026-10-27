"""`threads_memory_policies`: a project's own agent memory policy for project memories,
where its administrator changed the installation's default (memory.md MEM-2). No document:
the default holds. Personal memories follow each person's own setting (module A)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.kernel.persistence.documents import InsertOutcome
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.memories.domain.memory import AgentMemoryPolicy

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

POLICIES_COLLECTION_NAME: Final = "threads_memory_policies"


class StoredMemoryPolicy(StoredDocument):
    project_id: uuid.UUID = Field(alias="_id")
    personal: AgentMemoryPolicy | None = None
    """Stored before each person's own setting replaced the project's; never read."""
    project: AgentMemoryPolicy
    changed_by: uuid.UUID
    changed_at: datetime


@final
class MemoryPolicyRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            POLICIES_COLLECTION_NAME
        )

    async def find(self, project_id: ProjectId) -> AgentMemoryPolicy | None:
        found = await self._collection.find_one({"_id": project_id.value})
        return StoredMemoryPolicy.from_document(found).project if found is not None else None

    async def store(
        self, project_id: ProjectId, policy: AgentMemoryPolicy, actor: UserId, now: datetime
    ) -> None:
        stored = StoredMemoryPolicy(
            project_id=project_id.value,
            project=policy,
            changed_by=actor.value,
            changed_at=now,
        )
        document = stored.to_document()
        if await self._collection.insert_one(document) is InsertOutcome.DUPLICATE_KEY:
            del document["_id"]
            await self._collection.update_one({"_id": project_id.value}, {"$set": document})
